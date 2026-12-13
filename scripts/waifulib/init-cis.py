# encoding: utf-8
# init-cis.py -- CI scripts for init
#
# waf is expected at the project root. Python is installed only if the image
# has none.
#
# Replaced in the scripts:
#   @URL@ -- public URL of the project, from origin in Git
#   @DIR@ -- directory it's cloned to

# python3 is on all three systems, python isn't on macOS
GITHUB = '''name: Build
on: [push, pull_request]
jobs:
  build:
    runs-on: ${{ matrix.os }}
    strategy:
      fail-fast: false
      matrix:
        os: [ubuntu-latest, windows-latest, macos-latest]
    steps:
    - name: Checkout
      uses: actions/checkout@v7
      with:
        submodules: recursive
    - name: Build
      run: python3 waf configure build
'''

GITLAB = '''build:
  image: debian:stable
  variables:
    GIT_SUBMODULE_STRATEGY: recursive
  before_script:
  - apt-get update
  - apt-get install -y build-essential python3
  script:
  - python3 waf configure build
'''

# image, missing package, Waf command
SRHT = '''image: %s
packages:
- %s
sources:
- @URL@
tasks:
- build: |
    cd @DIR@
    %s configure build
'''

# id      -- value of --ci
# aliases -- other values of --ci. Optional
# files   -- name and contents of each script
CIS = [
	{
		'id'     : 'github',
		'files'  : [
			('.github/workflows/build.yml', GITHUB),
		],
	},
	{
		'id'     : 'gitlab',
		'files'  : [
			('.gitlab-ci.yml', GITLAB),
		],
	},
	{
		'id'     : 'srht',
		'aliases': ['sr.ht', 'sourcehut'],
		# git.sr.ht submits at most 4 manifests per push
		'files'  : [
			('.builds/alpine.yml', SRHT % ('alpine/latest', 'build-base', './waf')),
			('.builds/freebsd.yml', SRHT % ('freebsd/latest', 'lang/python', './waf')),
			('.builds/netbsd.yml', SRHT % ('netbsd/latest', 'python311', 'python3.11 waf')),
			('.builds/openbsd.yml', SRHT % ('openbsd/latest', 'python3', 'python3 waf')),
		],
	},
]
