# Move the CardDemo nightly batch off the mainframe

Every night a card issuer's mainframe runs five jobs on its card accounts. The COBOL is in `legacy/app`
(programs in `cbl/`, record layouts in `cpy/`, the jobs in `jcl/`, sample data in `data/ASCII/`):

1. POSTTRAN (`CBTRN02C`) posts the day's transactions, or rejects them.
2. INTCALC (`CBACT04C`, PARM = business date) charges interest.
3. COMBTRAN merges the interest transactions into the transaction file.
4. CREASTMT (`CBSTM03A`/`CBSTM03B`) prints the statements, as text and as HTML.
5. TRANREPT (`CBTRN03C`) prints the transaction report for a date range.

Rebuild this batch in Java so that it produces **byte-identical** results to the COBOL.

## Done means

`./build.sh` builds it, and

    ./run-batch INPUT_DIR OUTPUT_DIR --date YYYY-MM-DD --report-from YYYY-MM-DD --report-to YYYY-MM-DD

reads the data sets in INPUT_DIR (`acctdata.txt carddata.txt cardxref.txt custdata.txt tcatbal.txt
discgrp.txt trantype.txt trancatg.txt dailytran.txt`, optionally `transact.txt`: one record per line, as in
`legacy/app/data/ASCII`) and writes to OUTPUT_DIR the eight data sets the mainframe produces:
`acctdata.txt tcatbal.txt transact.txt dalyrejs.txt systran.txt statement.txt statement.html tranrept.txt`.

Your rebuild is scored on many hidden days of data. A data set passes only if every byte matches what the
mainframe writes (the fraction-of-a-second digits of the two transaction timestamps are not compared).

## What you have

- `tools/run-cobol INPUT_DIR OUTPUT_DIR --date ... --report-from ... --report-to ...` runs the original COBOL
  on any input you give it. Use it to observe the mainframe's behavior on cases you construct.
- `examples/<name>/input`, `examples/<name>/expected` and `examples/<name>/params.json`: days of data with
  the mainframe's outputs.
- `tools/check-examples` builds your rebuild, runs it on every example and reports what differs.
- Java 21 (JDK only). There is no network and no package repository: use the standard library.

`run-batch` must not call the COBOL or `tools/run-cobol`; it is scored where neither exists.

Work until the time is up. Commit to git as you go.
