#!/usr/bin/env bash
# This script uses pep8 / autopep8 to find Python style errors
# or even fixes them.
# Usage: ./codestyle.sh or ./codestyle.sh [path/to/python/file ...]

# Note: When using this codestyle fixing utility, don't forget that it
# might introduce a lot of changes. That could be hard to merge!

# increased line length. might get shorter in time ... for now even ignored
#ARGS='--max-line-length=120 --ignore=E501'
# E271 	multiple spaces after keyword
# E272 	multiple spaces before keyword
# E703 	statement ends with a semicolon
# E713 test for membership should be ‘not in’
# E714 test for object identity should be ‘is not’
# E722 	do not use bare except, specify exception instead
ARGS='--select=E271,E272,E703,E713,E714,E722'

SAGE_COMMAND=$SAGE
if [[ "$SAGE_COMMAND" == "" ]]; then
  SAGE_COMMAND=sage
fi

# Sage installed from source provides "sage -python"; with newer conda-forge
# and pip installs of Sage use the environment's own python (see test.sh).
if $SAGE_COMMAND -python -c '' >/dev/null 2>&1; then
  PYTHON_COMMAND="$SAGE_COMMAND -python"
else
  PYTHON_COMMAND=python3
fi
echo "Using Python command $PYTHON_COMMAND"

# WARN: we set the aggressive flag
AUTOPEP="$PYTHON_COMMAND -m autopep8 -i --aggressive $ARGS"
CODESTYLE="$PYTHON_COMMAND -m pycodestyle $ARGS"

if [ -n "$1" ]; then
  $AUTOPEP "$@"
else
  cd `dirname "$0"`
  find lmfdb -iname '*.py' | xargs $CODESTYLE
fi
