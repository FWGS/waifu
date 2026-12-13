#!/bin/bash

TOOLS="msvs,clang_compilation_database,color_msvc,msvc_pdb,gccdeps,msvcdeps,pthread"
PRELUDE=$'\tfrom waflib import Context\n\tContext.WAIFUVERSION=\'1.4.0\'\n\tsys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), \'scripts\', \'waifulib\'))'

# a set of relatively stable tools
# TODO: make it possible to override this list
WAIFU_TOOLS="gitversion,reconfigure,msdev,fwgslib,cxx11,force_32bit,subproject,strip_on_install,enforce_pic,init,init-code-templates,init-licenses,init-cis"

# init runs without wscript, so it's loaded here
WAIFU_PRELUDE=$'\n\tfrom waflib.extras import init'

echo "-- Building waf without waifu extensions: $TOOLS"

pushd wafsrc
	./waf-light "--tools=$TOOLS" "--prelude=$PRELUDE" --nostrip
	mv waf ../waf-noext
popd

get_waifu_tools()
{
	OLD_IFS=$IFS
	IFS=","
	retval=""
	for i in $WAIFU_TOOLS; do
		retval="$retval,$PWD/scripts/waifulib/$i.py"
	done
	IFS=$OLD_IFS
	echo "$retval"
}

TOOLS=$TOOLS$(get_waifu_tools)
echo "-- Building waf with waifu extensions: $TOOLS"

pushd wafsrc
	./waf-light "--tools=$TOOLS" "--prelude=$PRELUDE$WAIFU_PRELUDE" --nostrip
	mv waf ../waf-ext
popd
