#!/bin/bash

if [ -z $1 ]; then
	echo "$0: <ext|noext>"
	exit 1
fi

die()
{
#	cat $1/config.log
	exit 1
}

# build waf
./build-waf.sh

# run tests
python3 waf-$1 configure build msdev clean || die build

# reconfigure needs a special case
python3 waf-$1 -t tests/reconfigure -o build-reconfigure configure --test-option || die build-reconfigure
python3 waf-$1 -t tests/reconfigure -o build-reconfigure configure --reconfigure || die build-reconfigure

# init is only in waf-ext
if [ "$1" = "ext" ]; then
	waf=$PWD/waf-ext
	tmp=$(mktemp -d) || die init

	# bare init writes nothing
	mkdir "$tmp/empty" || die init
	(cd "$tmp/empty" && python3 "$waf" init && [ -z "$(ls -A)" ]) || die init

	# templates build
	for i in program-c program-cxx lib-c lib-cxx; do
		mkdir "$tmp/$i" || die init
		(cd "$tmp/$i" && python3 "$waf" init --type=${i%-*} --lang=${i#*-} && python3 "$waf" configure build) || die init
	done

	# license notice and SPDX headers
	mkdir "$tmp/notice" "$tmp/spdx" || die init
	(cd "$tmp/notice" && python3 "$waf" init --type=lib --lang=cxx --license=gplv3 &&
		[ "$(sed -n 2p src/notice.cpp)" = "notice.cpp - library implementation" ] &&
		grep -q "GNU General Public License" src/notice.cpp include/notice.h && python3 "$waf" configure build) || die init
	(cd "$tmp/spdx" && python3 "$waf" init --type=program --license=mit --spdx &&
		[ "$(sed -n 1p src/main.c)" = "// SPDX-License-Identifier: MIT" ] &&
		[ "$(sed -n 1p include/spdx.h)" = "// SPDX-License-Identifier: MIT" ] && python3 "$waf" configure build) || die init
	(cd "$tmp/empty" && python3 "$waf" init --type=program --spdx) && die init

	# existing sources build
	mkdir -p "$tmp/existing/source" "$tmp/existing/include/existing" || die init
	printf 'int Existing_Zero( void );\n' > "$tmp/existing/include/existing/zero.h"
	printf '#include <existing/zero.h>\nint Existing_Zero( void ) { return 0; }\n' > "$tmp/existing/source/zero.c"
	printf '#include <existing/zero.h>\nint main( void ) { return Existing_Zero(); }\n' > "$tmp/existing/source/main.c"
	(cd "$tmp/existing" && python3 "$waf" init --type=program && python3 "$waf" configure build && ./build/existing) || die init

	# wscript is never overwritten
	(cd "$tmp/existing" && python3 "$waf" init --type=program) && die init

	# --no-scan ignores existing sources
	mkdir "$tmp/no-scan" || die init
	printf 'not a source\n' > "$tmp/no-scan/broken.c"
	(cd "$tmp/no-scan" && python3 "$waf" init --no-scan && python3 "$waf" configure build && ./build/no-scan) || die init

	# license, readme and CI for an existing project
	(cd "$tmp/existing" && python3 "$waf" init --license=mit --readme --ci=github,gitlab,srht &&
		[ -f LICENSE ] && [ -f README.md ] && [ -f .github/workflows/build.yml ] && [ -f .gitlab-ci.yml ] && [ -f .builds/alpine.yml ]) || die init

	# dependency as a subproject of its parent
	mkdir -p "$tmp/parent/3rdparty/dep/src" || die init
	printf 'int Dep_Zero( void );\n' > "$tmp/parent/3rdparty/dep/src/dep.h"
	printf '#include "dep.h"\nint Dep_Zero( void ) { return 0; }\n' > "$tmp/parent/3rdparty/dep/src/dep.c"
	printf '#include "dep.h"\nint main( void ) { return Dep_Zero(); }\n' > "$tmp/parent/main.c"
	printf 'def options(opt):\n\topt.load("compiler_c")\n\topt.recurse("3rdparty/dep")\n' > "$tmp/parent/wscript"
	printf 'def configure(conf):\n\tconf.load("compiler_c")\n\tconf.recurse("3rdparty/dep")\n' >> "$tmp/parent/wscript"
	printf 'def build(bld):\n\tbld.recurse("3rdparty/dep")\n\tbld.program(source = "main.c", target = "parent", use = "dep_static")\n' >> "$tmp/parent/wscript"
	(cd "$tmp/parent/3rdparty/dep" && python3 "$waf" init --project=src) || die init
	(cd "$tmp/parent" && python3 "$waf" configure build && ./build/parent) || die init

	rm -rf "$tmp"
fi
