#!/bin/bash
# Usage: tests/run_test.sh <a BTA 8.0.1 world to copy region r.0.0 from> <BTA 8.0.1 server or client jar>
set -e
T=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d)/macrotest
python3 "$T/make_test_world.py" "$1" "$W"
python3 "$T/../macros/basket_to_chest.py" "$W" --apply
C=$(mktemp -d); javac -proc:none -cp "$2" -d "$C" "$T/CheckTE.java"
java -cp "$2:$C" CheckTE "$W/dimensions/0/region/r.0.0.mcr"
