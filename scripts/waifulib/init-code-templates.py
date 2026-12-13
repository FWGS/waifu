# encoding: utf-8
# init-code-templates.py -- languages, project types and source templates for init
#
# Replaced in target names, file names and contents:
#   @NAME@  -- project name
#   @IDENT@ -- project name as a C identifier
#   @MACRO@ -- the same in upper case
#   @EXT@   -- extension of source files

# id       -- value of --lang
# name     -- name in messages
# aliases  -- other values of --lang
# tool     -- Waf tool of the compiler
# sources  -- source extensions, the first is for new files
# compiler -- variable with compiler name
# flags    -- variable with compiler flags
# filter   -- fwgslib function that drops unsupported flags
LANGUAGES = [
	{
		'id'      : 'c',
		'name'    : 'C',
		'aliases' : [],
		'tool'    : 'compiler_c',
		'sources' : ['.c'],
		'compiler': 'COMPILER_CC',
		'flags'   : 'CFLAGS',
		'filter'  : 'filter_cflags',
	},
	{
		'id'      : 'cxx',
		'name'    : 'C++',
		'aliases' : ['c++', 'cpp'],
		'tool'    : 'compiler_cxx',
		'sources' : ['.cpp', '.cc', '.cxx'],
		'compiler': 'COMPILER_CXX',
		'flags'   : 'CXXFLAGS',
		'filter'  : 'filter_cxxflags',
	},
]

# Header extensions
HEADERS = ['.h', '.hpp', '.hh', '.hxx']

# Include paths even if the headers are only in their subdirectories
INCLUDE_DIRS = ['include', 'includes', 'inc']

# Defaults for a new project
DEFAULT_LANGUAGE = 'c'
DEFAULT_TYPE = 'program'

# Default for existing sources, if no entry is found in them
EXISTING_TYPE = 'lib'

# Start of new source files if the license is known, HEADER_SPDX with --spdx
#   @FILE@        -- file name
#   @DESCRIPTION@ -- file description
#   @NOTICE@      -- notice of the license
#   @SPDX@        -- SPDX identifier of the license
#   @YEAR@        -- current year
#   @AUTHOR@      -- user.name from Git config
HEADER = '''/*
@FILE@ - @DESCRIPTION@
@NOTICE@
*/

'''

HEADER_SPDX = '''// SPDX-License-Identifier: @SPDX@

'''

PROGRAM_H = '''#ifndef @MACRO@_H
#define @MACRO@_H

#define @MACRO@_GREETING "Hello, world!"

#endif // @MACRO@_H
'''

PROGRAM_C = '''#include <stdio.h>
#include "@NAME@.h"

int main( void )
{
	puts( @MACRO@_GREETING );
	return 0;
}
'''

PROGRAM_CXX = '''#include <cstdio>
#include "@NAME@.h"

int main()
{
	std::puts( @MACRO@_GREETING );
	return 0;
}
'''

LIB_H = '''#ifndef @MACRO@_H
#define @MACRO@_H

#if defined( _WIN32 ) || defined( __CYGWIN__ )
	#define @MACRO@_DLLEXPORT __declspec( dllexport )
	#define @MACRO@_DLLIMPORT __declspec( dllimport )
#elif defined( __GNUC__ )
	#define @MACRO@_DLLEXPORT __attribute__(( visibility( "default" )))
	#define @MACRO@_DLLIMPORT
#else
	#define @MACRO@_DLLEXPORT
	#define @MACRO@_DLLIMPORT
#endif

// @MACRO@_BUILD: building the shared library
// @MACRO@_STATIC: building or using the static library
#if defined( @MACRO@_STATIC )
	#define @MACRO@_API
#elif defined( @MACRO@_BUILD )
	#define @MACRO@_API @MACRO@_DLLEXPORT
#else
	#define @MACRO@_API @MACRO@_DLLIMPORT
#endif

#ifdef __cplusplus
extern "C" {
#endif

@MACRO@_API const char *@IDENT@_hello( void );

#ifdef __cplusplus
}
#endif

#endif // @MACRO@_H
'''

# valid in both C and C++
LIB_C = '''#include "@NAME@.h"

@MACRO@_API const char *@IDENT@_hello( void )
{
	return "Hello, world!";
}
'''

# id       -- value of --type
# name     -- name in messages
# entry    -- regular expression that tells this type in existing sources. Optional
# targets  -- what is built
#   function -- Waf function
#   target   -- target name
#   exports  -- exports include paths in a subproject. Optional
# template -- new project of this type. Optional
#   source         -- source patterns
#   includes       -- include paths
#   files          -- name, description and contents of each file. Contents
#                     are a string, or a dictionary by language id
#   defines        -- defines by Waf function. Optional
#   export_defines -- exported defines in a subproject, by Waf function. Optional
#   export_macro   -- marks exported symbols, the rest is hidden. Optional
TYPES = [
	{
		'id'      : 'program',
		'name'    : 'program',
		'entry'   : r'\b(?:w?main|w?WinMain)\s*\(',
		'targets' : [
			{ 'function': 'program', 'target': '@NAME@' },
		],
		'template': {
			'source'  : ['src/*@EXT@'],
			'includes': ['include'],
			'files'   : [
				('include/@NAME@.h', 'common definitions', PROGRAM_H),
				('src/main@EXT@', 'program entry point', { 'c': PROGRAM_C, 'cxx': PROGRAM_CXX }),
			],
		},
	},
	{
		'id'      : 'lib',
		'name'    : 'library',
		'targets' : [
			# on Windows the name is taken by import library of shlib
			{ 'function': 'shlib', 'target': '@NAME@', 'exports': True },
			{ 'function': 'stlib', 'target': '@NAME@_static', 'exports': True },
		],
		'template': {
			'source'  : ['src/*@EXT@'],
			'includes': ['include'],
			'files'   : [
				('include/@NAME@.h', 'public interface', LIB_H),
				('src/@NAME@@EXT@', 'library implementation', LIB_C),
			],
			'defines' : {
				'shlib': ['@MACRO@_BUILD'],
				'stlib': ['@MACRO@_STATIC'],
			},
			'export_defines': {
				'stlib': ['@MACRO@_STATIC'],
			},
			'export_macro': '@MACRO@_API',
		},
	},
]
