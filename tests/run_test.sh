#!/bin/bash
# Usage: tests/run_test.sh <a BTA 8.0.1 world to copy region r.0.0 from> <BTA 8.0.1 server or client jar>
set -e
T=$(cd "$(dirname "$0")" && pwd); W=$(mktemp -d)/macrotest
python3 "$T/make_test_world.py" "$1" "$W"
python3 "$T/../macros/basket_to_chest.py" "$W" --apply
C=$(mktemp -d); javac -proc:none -cp "$2" -d "$C" "$T/CheckTE.java"
java -cp "$2:$C" CheckTE "$W/dimensions/0/region/r.0.0.mcr"
W2=$(mktemp -d)/furnacetest
python3 "$T/make_furnace_world.py" "$1" "$W2"
python3 "$T/../macros/chest_to_furnace.py" "$W2" --fuel --collect --apply
java -cp "$2:$C" CheckTE "$W2/dimensions/0/region/r.0.0.mcr"
for v in plain finished; do
  W3=$(mktemp -d)/marble_$v
  python3 "$T/make_marble_world.py" "$1" "$W3" $v
  if [ $v = finished ]; then python3 "$T/../macros/chest_to_furnace.py" "$W3" --material marble --collect-only --store-in white --apply
  else python3 "$T/../macros/chest_to_furnace.py" "$W3" --material marble --fuel --collect --store-in white --apply; fi
  java -cp "$2:$C" CheckTE "$W3/dimensions/0/region/r.0.0.mcr"
done
for v in plain olivine logsonly; do
  W4=$(mktemp -d)/wood_$v
  python3 "$T/make_wood_world.py" "$1" "$W4" $v
  python3 "$T/../macros/chest_to_furnace.py" "$W4" --fuel --collect --apply
  java -cp "$2:$C" CheckTE "$W4/dimensions/0/region/r.0.0.mcr"
done
