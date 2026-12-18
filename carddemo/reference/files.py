"""CardDemo record files: length and keys, read from the copybooks (app/cpy) and the programs' SELECTs.

Offsets are 0-based. Every record field is DISPLAY (no COMP-3), so a record is printable text.
"""

# name: (record length, (key offset, key length), alternate key or None)
KSDS = {
    "ACCTFILE": (300, (0, 11), None),          # CVACT01Y ACCT-ID
    "CARDFILE": (150, (0, 16), None),          # CVACT02Y CARD-NUM
    "XREFFILE": (50, (0, 16), (25, 11)),       # CVACT03Y XREF-CARD-NUM, alt XREF-ACCT-ID (CBACT04C)
    "CUSTFILE": (500, (0, 9), None),           # CVCUS01Y CUST-ID
    "TCATBALF": (50, (0, 17), None),           # CVTRA01Y TRAN-CAT-KEY
    "DISCGRP": (50, (0, 16), None),            # CVTRA02Y DIS-GROUP-KEY
    "TRANTYPE": (60, (0, 2), None),            # CVTRA03Y TRAN-TYPE
    "TRANCATG": (60, (0, 6), None),            # CVTRA04Y TRAN-CAT-KEY
    "TRANFILE": (350, (0, 16), None),          # CVTRA05Y TRAN-ID
    "TRXFL": (350, (0, 32), None),             # COSTM01 card + tran id (CREASTMT)
}

# Input data set name (app/data/ASCII) for each master file.
SOURCES = {
    "ACCTFILE": "acctdata.txt",
    "CARDFILE": "carddata.txt",
    "XREFFILE": "cardxref.txt",
    "CUSTFILE": "custdata.txt",
    "TCATBALF": "tcatbal.txt",
    "DISCGRP": "discgrp.txt",
    "TRANTYPE": "trantype.txt",
    "TRANCATG": "trancatg.txt",
}

DALYTRAN_LEN = 350
DALYREJS_LEN = 430
STMT_LEN = 80
HTML_LEN = 100
REPORT_LEN = 133

# Offsets inside a CVTRA05Y transaction record.
TRAN_CARD = (262, 16)      # TRAN-CARD-NUM, JCL position 263
TRAN_PROC_DATE = (304, 10)  # TRAN-PROC-TS date part, JCL position 305
