#!/bin/sh
# Compile the CardDemo batch programs, the z/OS service stubs, the PARM driver and the REPRO utilities.
# Runs inside the reference image: $1 = CardDemo app/ directory, $2 = this directory, $3 = output bin/.
set -eu
SRC=$1; HERE=$2; BIN=$3
OPTS="-std=ibm -fbinary-truncate -fsign=EBCDIC"
mkdir -p "$BIN" /tmp/cpy /tmp/gen
# CUSTREC.cpy indents its fields with tab characters, which no mainframe editor stores; expanded, they
# push the PICTURE clauses past column 72. Give such lines the indentation of their sibling copybook
# CVCUS01Y (level number in column 12), leaving every other line as it is.
for f in "$SRC"/cpy/*; do
  sed 's/^[[:space:]]*	[[:space:]]*/           /' "$f" > /tmp/cpy/$(basename "$f")
done
cd "$BIN"
for s in "$HERE"/stubs/*.cbl; do cobc -m $OPTS -I /tmp/cpy -o "$(basename "$s" .cbl).so" "$s"; done
# Main programs that read only files.
for p in CBACT01C CBACT02C CBACT03C CBCUS01C CBTRN01C CBTRN02C CBTRN03C; do
  cobc -x $OPTS -I /tmp/cpy -o "$p" "$(ls "$SRC"/cbl/$p.* | head -1)"
done
# CBSTM03A lines 266-291 walk z/OS control blocks (PSA at address 0, TCB, TIOT) only to DISPLAY the job
# and DD names on SYSOUT. Off the mainframe that dereferences address 0. Those lines are commented out;
# no file the program writes depends on them. This is the reference's only change to CardDemo logic.
awk 'NR>=266 && NR<=291 && length($0)>=7 { $0 = substr($0,1,6) "*" substr($0,8) } { print }' \
  "$SRC/cbl/CBSTM03A.CBL" > /tmp/CBSTM03A.CBL
cobc -x $OPTS -I /tmp/cpy -o CBSTM03A /tmp/CBSTM03A.CBL
# Programs entered with a PARM or CALLed: modules.
for p in CBACT04C CBSTM03B CSUTLDTC; do
  cobc -m $OPTS -I /tmp/cpy -o "$p.so" "$(ls "$SRC"/cbl/$p.* | head -1)"
done
cobc -x -free $OPTS -o PARMDRV "$HERE/PARMDRV.cbl"
python3 "$HERE/gen_utils.py" /tmp/gen
for u in /tmp/gen/*.cbl; do cobc -x -free $OPTS -o "$(basename "$u" .cbl)" "$u"; done
cobc --version | head -1 > cobc-version.txt
echo "$OPTS" > cobc-options.txt
ls "$BIN" | wc -l | xargs echo "built:"
