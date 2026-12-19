#!/bin/bash
set -euo pipefail
python -m pip install '.[api]' -r dev.txt
make check package
python -m pytest properties.py
python mutation.py
python -c 'import json;assert all(m["killed"] for m in json.load(open("results/mutations.json")))'
bash postgres-test.sh
