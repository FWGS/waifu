# Waifu Build System

[![Build Status](https://api.travis-ci.com/FWGS/waifu.svg?branch=master)](https://travis-ci.com/FWGS/waifu) 

This is a Waf build system with experimental tools developed for FWGS projects.

This repo is focused on developing our own tools, testing them, syncing with upstream and maybe sending back patches to original Waf in future.

## Build

We add some additional tools from original Waf extras and prelude to load waifulib is added.

To build use `build-waf.sh` shell script

## Running tests

```
$ sh run-tests.sh
```

If it succeded, then tests are not failed.

## Using in your project

`build-waf.sh` creates two waf binaries.
1) `waf-ext` as a prebuilt waf binary with stable tools.
2) `waf-noext` as a prebuilt vanilla waf binary, only with waifulib preloader.

They published to [GitHub Releases](https://github.com/FWGS/waifu/releases/) as well.

You may need to create `scripts/waifulib` folder where you will place `waf` binary.
Depending on your needs, copy modules from our `scripts/waifulib` folder to yours.

## Creating a new project

`waf-ext` has `init` command, that sets up a project in a directory. It does only what it was asked for and never overwrites existing files, run it without arguments to see what it can do:

```
$ ./waf init [--type=TYPE] [--lang=LANG] [--project=DIR] [--no-scan] [--name=NAME] [--license=LICENSE] [--spdx] [--readme] [--ci=CI]
```

`--type`, `--lang`, `--project` and `--no-scan` write a minimal `wscript`:

1) For C and C++ sources found in the directory. Project type is `program` if there is a `main` function, and `lib` otherwise, unless set with `--type`.
2) For a new project created from template, if there are no sources or they weren't looked for because of `--no-scan`. It's a hello world program (by default) or a library with export macros, in C (by default) or C++. Sources are placed in `src` and a header in `include`.
3) For sources in a subdirectory given with `--project`, like a submodule of a dependency that doesn't have `wscript`. It's a `lib` by default. If no sources were found or looked for, source and include paths in `wscript` are a guess to be corrected.

Libraries are built as both shared and static, the latter has `_static` suffix in its name.

If there is a `wscript` in parent directories, `wscript` is written as a subproject of it: without compilers setup and with include paths exported to other targets. Otherwise, Git repository is initialized and `.gitignore` is written, unless the directory is in a repository already.

`--license` writes `LICENSE`, one of `gplv3`, `lgplv2.1`, `agplv3`, `mit`, `bsd3`, `unlicense` or `cc0`. Source files of a new project start with a notice of the license, or with its SPDX identifier if `--spdx` is given. Existing sources are never touched. `--readme` writes a bare `README.md`. `--ci` writes CI scripts for a comma-separated list of `github`, `gitlab` and `srht`.

Languages, project types with their templates, licenses with their notices and CI scripts are data, they can be changed or added in `scripts/waifulib/init-code-templates.py`, `scripts/waifulib/init-licenses.py` and `scripts/waifulib/init-cis.py`.
