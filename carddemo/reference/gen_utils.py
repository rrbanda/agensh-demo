"""Write the GnuCOBOL load and unload utilities, one pair per indexed file (the role IDCAMS REPRO has on z/OS).

L-<FILE> reads fixed-length records from the record-sequential file named by DD_SEQ and writes them to the
indexed file named by DD_KSDS. U-<FILE> reads the indexed file in key order and writes the records back out.
"""
import pathlib
import sys

from files import KSDS


def select_ksds(length, key, alt):
    off, klen = key
    lines = [
        '    SELECT KS-F ASSIGN TO "KSDS" ORGANIZATION INDEXED',
        "        ACCESS DYNAMIC RECORD KEY IS KS-KEY",
    ]
    if alt:
        lines.append("        ALTERNATE RECORD KEY IS KS-ALT")
    lines.append("        FILE STATUS IS KS-ST.")
    return lines


def record_ksds(length, key, alt):
    """Lay out KS-REC so that KS-KEY (and KS-ALT) sit at their offsets."""
    fields = [(key[0], key[1], "KS-KEY")]
    if alt:
        fields.append((alt[0], alt[1], "KS-ALT"))
    fields.sort()
    out, pos = ["01 KS-REC."], 0
    for off, flen, name in fields:
        if off > pos:
            out.append(f"    05 FILLER PIC X({off - pos}).")
        out.append(f"    05 {name} PIC X({flen}).")
        pos = off + flen
    if pos < length:
        out.append(f"    05 FILLER PIC X({length - pos}).")
    return out


def program(name, kind, length, key, alt):
    io = (
        ["    OPEN INPUT SQ-F OUTPUT KS-F"]
        if kind == "L"
        else ["    OPEN INPUT KS-F OUTPUT SQ-F"]
    )
    body = (
        [
            "    PERFORM UNTIL 1 = 0",
            "        READ SQ-F AT END EXIT PERFORM END-READ",
            "        MOVE SQ-REC TO KS-REC",
            "        WRITE KS-REC INVALID KEY",
            '            DISPLAY "DUPLICATE KEY " KS-KEY UPON SYSERR',
            "            MOVE 8 TO RETURN-CODE",
            "        END-WRITE",
            "        ADD 1 TO N",
            "    END-PERFORM",
        ]
        if kind == "L"
        else [
            "    PERFORM UNTIL 1 = 0",
            "        READ KS-F NEXT AT END EXIT PERFORM END-READ",
            "        MOVE KS-REC TO SQ-REC",
            "        WRITE SQ-REC",
            "        ADD 1 TO N",
            "    END-PERFORM",
        ]
    )
    src = [
        "IDENTIFICATION DIVISION.",
        f"PROGRAM-ID. {kind}-{name}.",
        "ENVIRONMENT DIVISION.",
        "INPUT-OUTPUT SECTION.",
        "FILE-CONTROL.",
        '    SELECT SQ-F ASSIGN TO "SEQ" ORGANIZATION SEQUENTIAL',
        "        FILE STATUS IS SQ-ST.",
        *select_ksds(length, key, alt),
        "DATA DIVISION.",
        "FILE SECTION.",
        "FD SQ-F.",
        f"01 SQ-REC PIC X({length}).",
        "FD KS-F.",
        *record_ksds(length, key, alt),
        "WORKING-STORAGE SECTION.",
        "01 SQ-ST PIC XX.",
        "01 KS-ST PIC XX.",
        "01 N PIC 9(9) VALUE 0.",
        "PROCEDURE DIVISION.",
        *io,
        "    IF SQ-ST NOT = '00' OR KS-ST NOT = '00'",
        '        DISPLAY "OPEN FAILED SEQ=" SQ-ST " KSDS=" KS-ST UPON SYSERR',
        "        MOVE 12 TO RETURN-CODE",
        "        STOP RUN",
        "    END-IF",
        *body,
        "    CLOSE SQ-F KS-F",
        f'    DISPLAY "{kind}-{name} " N UPON SYSERR',
        "    STOP RUN.",
    ]
    return "\n".join(src) + "\n"


def main(out):
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    for name, (length, key, alt) in KSDS.items():
        for kind in ("L", "U"):
            (out / f"{kind}-{name}.cbl").write_text(program(name, kind, length, key, alt))


if __name__ == "__main__":
    main(sys.argv[1])
