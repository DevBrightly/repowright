#!/bin/sh
set -eu

cd "$(dirname "$0")/.."
python -m compileall -q src
PYTHONPATH=src python -m unittest discover -s tests -v
