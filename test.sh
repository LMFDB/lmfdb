#!/usr/bin/env bash
# This script runs pytest for the whole project.
# It also generates a coverage report when the "pytest-cov" plugin is
# installed, including a HTML report

# Note: to run the tests, sage must be in your path.  If necessary do
# export PATH=$PATH:/path/to/sage
# or set SAGE=/path/to/sage.  With Sage from conda-forge or pip, activate
# its environment first; the script then uses that environment's python.
# To run it, first install or upgrade "pytest", "pytest-cov" and
# "pyflakes".  e.g. $ pip install --user -U pytest pytest-cov pyflakes
# or $ sage -pip install --user -U pytest pytest-cov pyflakes
# or inside the Sage environment: $ easy_install -U pytest
#                                 $ easy_install -U pytest-cov
#                                 $ easy_install -U pyflakes
# Second, call it in three ways, either
# $ ./test.sh to test all
# or
# $ ./test.sh coverage
# to test all and report test coverage
# or (for example)
# $ ./test.sh  lmfdb/knowledge
# to test only a part of LMFDB
# To run tests with 3 cores in parallel, use
# $ ./test.sh -n 3

cd `dirname "$0"`

# get rid of all cached .pyc files!
find . -name '*.pyc' -delete

WHAT=''
COVER=''

if [[ "$1" == "coverage" ]]; then
  rm -rf lmfdb/htmlcov
  shift
  COVER='--cov=lmfdb --cov-report html'
fi

WHAT="$@"

SAGE_COMMAND=$SAGE
if [[ "$SAGE_COMMAND" == "" ]]; then
  SAGE_COMMAND=sage
fi

# Sage installed from source provides "sage -python".  The sage command of
# newer conda-forge and pip installs of Sage has no -python option; there the
# environment's own python is Sage's Python, so fall back to it.
if $SAGE_COMMAND -python -c '' >/dev/null 2>&1; then
  PYTHON_COMMAND="$SAGE_COMMAND -python"
elif python3 -c 'import sage.all' >/dev/null 2>&1; then
  PYTHON_COMMAND=python3
else
  echo "Could not find Sage: neither '$SAGE_COMMAND -python' works nor can python3 import sage.all" >&2
  exit 1
fi
echo "Using Python command $PYTHON_COMMAND"

echo "Running pyflakes..."
read PYFLAKES_ERRCNT < <(find . | grep "\.py$" | xargs $PYTHON_COMMAND -m pyflakes 2>&1 | tee /dev/stderr | grep "py:" -c)
if [[ $PYFLAKES_ERRCNT > 0 ]]; then
  echo "WARNING: pyflakes reported $PYFLAKES_ERRCNT error(s)"
else
  echo "pyflakes is happy"
fi

ARGS='-v -s'

if [[ -n $WHAT ]]; then
   eval "$PYTHON_COMMAND -m pytest $ARGS $COVER $WHAT"
else
   eval "$PYTHON_COMMAND -m pytest $ARGS $COVER lmfdb/"
fi

if [[ $PYFLAKES_ERRCNT > 0 ]]; then
    printf "\nWARNING: pyflakes reported $PYFLAKES_ERRCNT error(s)\n"
fi
