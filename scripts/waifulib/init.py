# encoding: utf-8
# init.py -- set up a project in a directory
# Copyright (C) 2026 a1batross
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.

'''
Init

Sets up a project in a directory: Git repository, minimal wscript, license,
readme and CI scripts. Never overwrites existing files.

Data files must be next to this one: init-code-templates.py, init-licenses.py and init-cis.py.

There is no wscript to load it from, so it's imported in Waf prelude:
		./waf-light --tools=init.py,init-code-templates.py,init-licenses.py,init-cis.py --prelude=$'\\tfrom waflib.extras import init'

Usage:
		./waf init
'''

import argparse, os, re, sys, time
from waflib import Context, Errors, Logs, Scripting, Utils

DESCRIPTION = '''Sets up a project in the directory. Does only what it was asked for and never
overwrites existing files.

wscript is written for sources found in the directory, or for a new project
created from template if there are none. If there is a wscript in parent
directories, it's written as a subproject of it.'''

EPILOG = '''types:     @TYPES@
languages: @LANGUAGES@
licenses:  @LICENSES@
CI:        @CI@

examples:
  %(prog)s --type=program
  %(prog)s --type=lib --lang=cxx --license=mit --readme --ci=github,srht
  %(prog)s --project=libfoo    wscript for a dependency in libfoo submodule'''

GITIGNORE = '''build/
.lock-waf*
.waf-*
.waf3-*
waf-2.*
waf3-2.*
*.pyc
__pycache__/
'''

WSCRIPT_TOP = '''
VERSION = '1.0'
APPNAME = @NAME@
top = '.'
'''

WSCRIPT_SUBMODULE = '''	if not conf.path.ant_glob(@GLOB@, dir = True):
		conf.fatal(@MESSAGE@)
'''

WSCRIPT_VISIBILITY = '''	# export only symbols marked with @MACRO@
	if conf.env.@COMPILER@ != 'msvc':
		conf.env.append_unique('@FLAGS@', conf.@FILTER@(['-fvisibility=hidden']))
'''

WSCRIPT_GUESS = '''	# TODO: sources and include paths are a guess
'''

README = '''# @NAME@
'''

README_BUILD = '''
## Building

0) (optional) Examine which build options are available: `./waf --help`.
1) Configure build: `./waf configure`.
2) Compile: `./waf build`.
'''

README_LICENSE = '''
## License

@LICENSE@, see [LICENSE](LICENSE).
'''

# data files, loaded when init runs
templates = None
licenses = None
cis = None

def load_data():
	global templates, licenses, cis

	path = os.path.dirname(os.path.abspath(__file__))
	templates = Context.load_module(os.path.join(path, 'init-code-templates.py'))
	licenses = Context.load_module(os.path.join(path, 'init-licenses.py')).LICENSES
	cis = Context.load_module(os.path.join(path, 'init-cis.py')).CIS

def subst(text, **kw):
	return re.sub('@([A-Z]+)@', lambda m: kw.get(m.group(1), m.group(0)), text)

def msg(text, result, color = 'GREEN'):
	Logs.pprint('NORMAL', '%s :' % text.ljust(40), sep = '')
	Logs.pprint(color, result)

def get_name(name):
	'''Project name that is safe as a file name'''
	name = re.sub('[^A-Za-z0-9_.+-]+', '_', name).strip('._-')
	if not re.search('[A-Za-z0-9]', name):
		return 'project'
	return name

def get_ident(name):
	'''Project name as a C identifier'''
	ident = re.sub('[^A-Za-z0-9_]', '_', name)
	if ident[0].isdigit():
		ident = '_' + ident
	return ident

def get_item(items, name):
	for item in items:
		if item['id'] == name:
			return item
	raise Errors.WafError('There is no %r in init data' % name)

def get_choice(items, value, what):
	'''Finds an item by id or alias, ignoring case, separators and v before version'''
	def normalize(x):
		return re.sub('v(?=[0-9])', '', re.sub('[-_ ]', '', x.lower()))

	for item in items:
		if normalize(value) in [normalize(x) for x in [item['id']] + item.get('aliases', [])]:
			return item

	raise Errors.WafError('Unknown %s %r, must be one of: %s' % (what, value, ', '.join(x['id'] for x in items)))

def find_parent(top):
	'''Closest parent directory with wscript, if any'''
	cur = os.path.dirname(top)
	while True:
		if os.path.isfile(os.path.join(cur, Context.WSCRIPT_FILE)):
			return cur

		parent = os.path.dirname(cur)
		if parent == cur:
			return None
		cur = parent

def scan(top, subdir = ''):
	'''Looks for sources and headers in subdir of top

	:returns: sources, directories with headers and skipped nested projects, relative to top
	'''
	sources = []
	hdrdirs = []
	nested = []
	root = os.path.join(top, *subdir.split('/')) if subdir else top
	source_exts = [ext for lang in templates.LANGUAGES for ext in lang['sources']]

	for path, dirs, files in os.walk(root):
		rel = os.path.relpath(path, top).replace(os.sep, '/')
		if rel == '.':
			rel = ''

		if path != root:
			# subprojects and submodules are built on their own
			if Context.WSCRIPT_FILE in files or '.git' in dirs or '.git' in files:
				nested.append(rel)
				del dirs[:]
				continue

			# Waf and CMake build directories
			if 'c4che' in dirs or 'CMakeCache.txt' in files:
				del dirs[:]
				continue

		dirs[:] = sorted(x for x in dirs if not x.startswith('.') and x != 'CMakeFiles')

		headers = False
		for f in sorted(files):
			ext = os.path.splitext(f)[1].lower()
			if ext in source_exts:
				sources.append(rel + '/' + f if rel else f)
			elif ext in templates.HEADERS:
				headers = True

		if headers:
			hdrdirs.append(rel or '.')

	return sources, hdrdirs, nested

def get_globs(sources):
	'''Glob patterns matching the sources and their languages'''
	globs = []
	exts = []

	for f in sources:
		ext = os.path.splitext(f)[1]
		pattern = f[:f.rfind('/') + 1] + '*' + ext
		if pattern not in globs:
			globs.append(pattern)
		exts.append(ext.lower())

	return globs, [x for x in templates.LANGUAGES if set(x['sources']) & set(exts)]

def get_includes(hdrdirs):
	'''Include paths from directories with headers'''
	includes = []

	for d in hdrdirs:
		parts = d.split('/')
		for i, part in enumerate(parts):
			if part.lower() in templates.INCLUDE_DIRS:
				d = '/'.join(parts[:i + 1])
				break

		if d not in includes:
			includes.append(d)

	return includes

def find_type(top, sources):
	'''Project type the sources look like and the file that tells so'''
	types = [(x, re.compile(x['entry'])) for x in templates.TYPES if x.get('entry')]

	for f in sources:
		try:
			code = Utils.readf(os.path.join(top, f))
		except EnvironmentError:
			continue

		for prjtype, entry in types:
			if entry.search(code):
				return prjtype, f

	return None, None

def to_list_literal(lst, indent):
	'''List literal, indent is the level of the line it starts at'''
	lst = [repr(x) for x in lst]
	if len(lst) < 3:
		return '[%s]' % ', '.join(lst)
	tabs = '\t' * indent
	return '[\n%s%s]' % (''.join('%s\t%s,\n' % (tabs, x) for x in lst), tabs)

class Project(object):
	'''What goes to wscript'''
	name = None
	vars = {}          # replaced in templates
	type = None
	langs = []
	globs = []
	includes = []
	template = {}      # set if created from template
	subproject = False # parent loads compilers and sets flags
	submodule = None   # must be checked out before configuring
	guess = False      # sources and include paths aren't known

def get_wscript(prj):
	tools = ' '.join(x['tool'] for x in prj.langs)
	export_macro = prj.template.get('export_macro')
	header = ''
	options = []
	configure = []

	if not prj.subproject:
		header = subst(WSCRIPT_TOP, NAME = repr(prj.name))
		options.append('\topt.load(%r)\n' % tools)
		configure.append('\tconf.load(%r)\n' % ('fwgslib ' + tools if export_macro else tools))

	if prj.submodule:
		message = 'Can\'t find %s submodule. Run `git submodule update --init --recursive`.' % prj.submodule
		configure.append(subst(WSCRIPT_SUBMODULE, GLOB = repr(prj.submodule + '/*'), MESSAGE = repr(message)))

	# from a subproject the flag would leak to its parent through shared environment
	if export_macro and not prj.subproject:
		lang = prj.langs[0]
		configure.append(subst(WSCRIPT_VISIBILITY, MACRO = subst(export_macro, **prj.vars),
			COMPILER = lang['compiler'], FLAGS = lang['flags'], FILTER = lang['filter']))

	# several targets share sources and include paths through variables
	targets = prj.type['targets']
	indent = 2 if len(targets) == 1 else 1
	common = [('source', 'bld.path.ant_glob(%s)' % to_list_literal(prj.globs, indent))]
	if prj.includes:
		common.append(('includes', to_list_literal(prj.includes, indent)))

	build = []
	if len(targets) > 1:
		build.append(''.join('\t%s = %s\n' % x for x in common))
		common = [(k, k) for k, v in common]

	for target in targets:
		func = target['function']
		args = common[:1] + [('target', repr(subst(target['target'], **prj.vars)))] + common[1:]

		# only a parent project can use the targets
		if prj.subproject and prj.includes and target.get('exports'):
			args.append(('export_includes', common[1][1]))

		for key in ('defines', 'export_defines'):
			defines = prj.template.get(key, {}).get(func)
			if defines and (prj.subproject or key == 'defines'):
				args.append((key, to_list_literal([subst(x, **prj.vars) for x in defines], 2)))

		just = max(len(k) for k, v in args)
		args = ''.join('\t\t%s = %s,\n' % (k.ljust(just), v) for k, v in args)
		build.append('\tbld.%s(\n%s\t)\n' % (func, args))

	if prj.guess:
		build[0] = WSCRIPT_GUESS + build[0]

	return '#! /usr/bin/env python\n# encoding: utf-8\n%s\ndef options(opt):\n%s\ndef configure(conf):\n%s\ndef build(bld):\n%s' % (
		header, '\n'.join(options) or '\tpass\n', '\n'.join(configure) or '\tpass\n', '\n'.join(build))

def run_git(ctx, top, args):
	'''Git output, None on failure'''
	try:
		return ctx.cmd_and_log(['git'] + args, cwd = top, quiet = Context.BOTH).strip()
	except Errors.WafError:
		return None

def get_legal(ctx, top, text):
	'''What is replaced in notice and text of a license

	:param text: where it's replaced, to warn only about what is used
	'''
	author = run_git(ctx, top, ['config', 'user.name'])
	if not author:
		author = '<copyright holders>'
		if '@AUTHOR@' in text:
			Logs.warn('Can\'t get user.name from Git config, set copyright holders yourself')

	return { 'YEAR': str(time.localtime().tm_year), 'AUTHOR': author }

def get_origin(ctx, top, name):
	'''Public URL of the project, a placeholder if it's not known'''
	url = run_git(ctx, top, ['remote', 'get-url', 'origin']) or ''

	# the URL gets committed and must be public: no credentials, no SSH
	for pattern in (
		r'^https?://(?:[^@/]*@)?([^@/:]+(?::[0-9]+)?)/([^@]+?)(?:\.git)?/*$',
		r'^(?:ssh|git)://(?:[^@/]*@)?([^@/:]+)(?::[0-9]+)?/([^@]+?)(?:\.git)?/*$',
		r'^[^@/:]+@([^@/:]+):([^@]+?)(?:\.git)?/*$'):
		m = re.match(pattern, url)
		if m:
			return 'https://%s/%s' % m.groups()

	Logs.warn('Can\'t get URL of origin from Git, set it in CI scripts yourself')
	return 'https://git.sr.ht/~user/%s' % name

def get_ci(ctx, top, name, ci):
	'''Names and contents of CI scripts'''
	files = []
	url = None

	for item in ci:
		for path, text in item['files']:
			if '@URL@' in text:
				url = url or get_origin(ctx, top, name)
				text = subst(text, URL = url, DIR = url[url.rfind('/') + 1:])
			files.append((path, text))

	return files

def create(top, path, text):
	'''Writes a new file, returns False if it already exists'''
	fname = os.path.join(top, *path.split('/'))
	if os.path.lexists(fname):
		msg('Creating %s' % path, 'already exists', 'YELLOW')
		return False

	Utils.check_dir(os.path.dirname(fname))
	try:
		Utils.writef(fname, text, encoding = 'utf-8')
	except EnvironmentError as e:
		raise Errors.WafError('Cannot write %r: %s' % (fname, e))
	msg('Creating %s' % path, 'ok')
	return True

def init_git(ctx, top):
	'''Initializes Git repository unless top is in one, returns True if top is its root'''
	if os.path.lexists(os.path.join(top, '.git')):
		msg('Git repository', 'already initialized')
		return True

	try:
		root = ctx.cmd_and_log(['git', 'rev-parse', '--show-toplevel'], cwd = top, quiet = Context.BOTH)
	except Errors.WafError as e:
		if not hasattr(e, 'returncode'):
			msg('Git repository', 'git not found', 'YELLOW')
			return False
	else:
		msg('Git repository', 'already initialized in %s' % root.strip())
		return False

	try:
		ctx.cmd_and_log(['git', 'init'], cwd = top, quiet = Context.BOTH)
	except Errors.WafError as e:
		raise Errors.WafError('Cannot initialize Git repository: %s' % (getattr(e, 'stderr', '').strip() or e))

	msg('Git repository', 'initialized')
	return True

def get_subdir(top, path):
	'''Subdirectory relative to top, empty for top itself'''
	try:
		subdir = os.path.relpath(os.path.join(top, path), top).replace(os.sep, '/')
	except ValueError:
		subdir = '..'

	if subdir == '..' or subdir.startswith('../') or not os.path.isdir(os.path.join(top, path)):
		raise Errors.WafError('%r is not a subdirectory of %r' % (path, top))

	return '' if subdir == '.' else subdir

def init_wscript(top, prj, lang, subdir, no_scan):
	'''Fills what goes to wscript

	:param lang: language from the command line, if any
	:param subdir: where the sources are, None if in top or to be created
	:returns: names, descriptions and contents of new source files
	'''
	if subdir and os.path.lexists(os.path.join(top, subdir, '.git')):
		prj.submodule = subdir

	sources = []
	if not no_scan:
		sources, hdrdirs, nested = scan(top, subdir or '')

	if sources:
		prj.globs, prj.langs = get_globs(sources)
		prj.includes = get_includes(hdrdirs)

		# main() of a dependency is from its tests and examples
		found = None
		if not prj.type and subdir is None:
			prj.type, found = find_type(top, sources)
		if not prj.type:
			prj.type = get_item(templates.TYPES, templates.EXISTING_TYPE)

		msg('Project type', '%s (detected by %s)' % (prj.type['name'], found) if found else prj.type['name'])
		msg('Project language', ' and '.join(x['name'] for x in prj.langs))
		if lang and [lang] != prj.langs:
			Logs.warn('Language is detected from existing sources, --lang is ignored')

		msg('Existing sources', '%d (%s)' % (len(sources), ', '.join(prj.globs)))
		msg('Include paths', ', '.join(prj.includes) or 'none', 'GREEN' if prj.includes else 'YELLOW')
		if nested:
			msg('Skipped nested projects', ', '.join(nested), 'YELLOW')

		return []

	lang = lang or get_item(templates.LANGUAGES, templates.DEFAULT_LANGUAGE)
	prj.langs = [lang]
	prj.vars['EXT'] = lang['sources'][0]
	files = []

	if subdir is not None:
		# nothing to create, the sources are supposed to be there
		prj.type = prj.type or get_item(templates.TYPES, templates.EXISTING_TYPE)
		prj.globs = [(subdir + '/' if subdir else '') + '*' + prj.vars['EXT']]
		prj.includes = [subdir or '.']
		prj.guess = True
	else:
		prj.type = prj.type or get_item(templates.TYPES, templates.DEFAULT_TYPE)
		if not prj.type.get('template'):
			raise Errors.WafError('There is no template to create a new %s from' % prj.type['name'])

		prj.template = prj.type['template']
		prj.globs = [subst(x, **prj.vars) for x in prj.template['source']]
		prj.includes = list(prj.template['includes'])

		for path, description, text in prj.template['files']:
			if isinstance(text, dict):
				if lang['id'] not in text:
					raise Errors.WafError('There is no template to create a new %s in %s from' % (prj.type['name'], lang['name']))
				text = text[lang['id']]
			files.append(tuple(subst(x, **prj.vars) for x in (path, description, text)))

	msg('Project type', prj.type['name'])
	msg('Project language', lang['name'])
	if not no_scan:
		msg('Existing sources', 'not found', 'YELLOW')

	return files

def init_project(ctx, top, args, wscript):
	'''Validates everything before writing anything'''
	parent = find_parent(top)
	lang = get_choice(templates.LANGUAGES, args.lang, 'language') if args.lang else None
	prjtype = get_choice(templates.TYPES, args.type, 'project type') if args.type else None
	license = get_choice(licenses, args.license, 'license') if args.license else None
	ci = [get_choice(cis, x, 'CI') for x in args.ci.split(',') if x] if args.ci else []
	subdir = get_subdir(top, args.project) if args.project is not None else None

	if ci and parent:
		raise Errors.WafError('CI scripts belong to the parent project in %r, not to its subproject' % parent)

	if args.spdx and not license:
		raise Errors.WafError('--spdx needs --license to tell what the license is')

	if args.spdx and not license.get('spdx'):
		raise Errors.WafError('There is no SPDX identifier for %s in init data' % license['name'])

	if wscript and os.path.lexists(os.path.join(top, Context.WSCRIPT_FILE)):
		raise Errors.WafError('%r already has a %s, refusing to overwrite it' % (top, Context.WSCRIPT_FILE))

	prj = Project()
	prj.type = prjtype
	prj.name = get_name(args.name or os.path.basename(top))
	prj.vars = { 'NAME': prj.name, 'IDENT': get_ident(prj.name), 'MACRO': get_ident(prj.name).upper() }
	prj.subproject = parent is not None
	files = []
	sources = []

	msg('Project name', prj.name)
	if parent:
		msg('Parent project', parent)

	if wscript:
		sources = init_wscript(top, prj, lang, subdir, args.no_scan)
		files.append((Context.WSCRIPT_FILE, get_wscript(prj)))

	if license:
		msg('License', license['name'])
	if args.spdx and not sources:
		Logs.warn('No source files are created, --spdx is ignored')

	Utils.check_dir(top)

	# Git is up to the parent project
	if not parent and init_git(ctx, top):
		create(top, '.gitignore', GITIGNORE)

	# @FILE@ and @DESCRIPTION@ are filled in per file
	header = ''
	legal = {}
	if license:
		if sources and (args.spdx or license.get('notice')):
			header = subst(templates.HEADER_SPDX if args.spdx else templates.HEADER,
				SPDX = license.get('spdx', ''), NOTICE = license.get('notice', '').rstrip('\n'))
		legal = get_legal(ctx, top, license['text'] + header)

	for path, description, text in sources:
		files.append((path, subst(header, FILE = path[path.rfind('/') + 1:], DESCRIPTION = description, **legal) + text))

	for path, text in files:
		create(top, path, text)

	if license and not create(top, 'LICENSE', subst(license['text'], **legal)):
		license = None

	if args.readme:
		text = subst(README, NAME = prj.name)
		if not parent:
			text += README_BUILD
		if license:
			text += subst(README_LICENSE, LICENSE = license['name'])
		create(top, 'README.md', text)

	for path, text in get_ci(ctx, top, prj.name, ci):
		create(top, path, text)

	if parent and wscript:
		Logs.info('Add %r to subprojects of %r', os.path.relpath(top, parent).replace(os.sep, '/'), os.path.join(parent, Context.WSCRIPT_FILE))

def get_parser():
	'''Parser of init options, works before the data is loaded'''
	parser = argparse.ArgumentParser(prog = '%s init' % Context.WAFNAME, add_help = False,
		description = DESCRIPTION, formatter_class = argparse.RawDescriptionHelpFormatter)
	parser.allow_abbrev = False

	parser.add_argument('--type', metavar = 'TYPE',
		help = 'write wscript for a project of this type')
	parser.add_argument('--lang', metavar = 'LANG',
		help = 'write wscript for a new project in this language')
	parser.add_argument('--project', metavar = 'DIR',
		help = 'write wscript for sources in this subdirectory, a submodule of a dependency for example')
	parser.add_argument('--no-scan', action = 'store_true',
		help = 'write wscript without looking for existing sources')
	parser.add_argument('--name', metavar = 'NAME',
		help = 'project name [default: directory name]')
	parser.add_argument('--license', metavar = 'LICENSE',
		help = 'write LICENSE and start new source files with a notice of the license')
	parser.add_argument('--spdx', action = 'store_true',
		help = 'start new source files with SPDX identifier of the license instead')
	parser.add_argument('--readme', action = 'store_true',
		help = 'write bare README.md')
	parser.add_argument('--ci', metavar = 'CI',
		help = 'write CI scripts, comma-separated')
	return parser

def get_epilog():
	'''Choices for the options, from the data'''
	def ids(items, *notes):
		return ', '.join(x['id'] + ''.join(' (%s)' % note for name, note in notes if name == x['id']) for x in items)

	return subst(EPILOG,
		TYPES = ids(templates.TYPES, (templates.DEFAULT_TYPE, 'default'), (templates.EXISTING_TYPE, 'default for existing sources')),
		LANGUAGES = ids(templates.LANGUAGES, (templates.DEFAULT_LANGUAGE, 'default')),
		LICENSES = ids(licenses),
		CI = ids(cis))

def run(current_directory):
	'''Returns True if init was the command, so there is nothing left for Waf'''
	Logs.init_log()

	# unknown arguments are left for Waf
	timer = Utils.Timer()
	parser = get_parser()
	args, argv = parser.parse_known_args(sys.argv[1:])

	ctx = Context.create_context('options', run_dir = current_directory)
	ctx.parser.allow_abbrev = False
	options, commands = ctx.parse_cmd_args(argv, current_directory, allow_unknown = True)
	if not commands or commands[0] != 'init':
		# init was an argument of another option
		return False

	Logs.enable_colors({'yes' : 2, 'auto' : 1, 'no' : 0}[options.colors])
	load_data()

	if len(commands) > 1 and not options.whelp:
		raise Errors.WafError('init can\'t be combined with other commands and options: %s' % ' '.join(commands[1:]))

	# nothing is done by default
	wscript = bool(args.type or args.lang or args.project is not None or args.no_scan)
	if options.whelp or not (wscript or args.license or args.readme or args.ci):
		parser.epilog = get_epilog()
		parser.print_help()
		return True

	init_project(ctx, options.top or current_directory, args, wscript)
	Logs.info('%r finished successfully (%s)', 'init', timer)
	return True

class InitContext(Context.Context):
	'''sets up a project in the directory, run it without arguments to see how'''
	# only for help, the work is done before Waf looks for wscript
	cmd = 'init'
	fun = 'init'

def waf_entry_point(current_directory, version, wafdir):
	# Waf doesn't start without wscript, so init runs first
	if 'init' in sys.argv[1:]:
		try:
			if run(current_directory):
				return
		except Errors.WafError as e:
			Logs.error(e.msg)
			sys.exit(1)

	inst_waf_entry_point(current_directory, version, wafdir)

inst_waf_entry_point = Scripting.waf_entry_point
Scripting.waf_entry_point = waf_entry_point
