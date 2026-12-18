"""Run CardDemo's nightly batch cycle on GnuCOBOL, as the JCL in app/jcl runs it on z/OS.

    python3 cycle.py BIN INPUT_DIR OUTPUT_DIR [--date YYYY-MM-DD] [--report-from D --report-to D]

INPUT_DIR holds the data sets as text, one record per line (the layout of app/data/ASCII):
acctdata.txt carddata.txt cardxref.txt custdata.txt tcatbal.txt discgrp.txt trantype.txt trancatg.txt
dailytran.txt, and optionally transact.txt (transactions already on file before tonight's run).

Steps, each named after its job:
  POSTTRAN  CBTRN02C posts dailytran into TRANFILE, ACCTFILE and TCATBALF; rejects go to DALYREJS
  INTCALC   CBACT04C, PARM=<date>00, writes interest transactions to SYSTRAN and updates ACCTFILE
  COMBTRAN  SORT TRANSACT backup + SYSTRAN by TRAN-ID, REPRO into TRANFILE
  CREASTMT  SORT TRANFILE by card number and TRAN-ID into TRXFL, CBSTM03A writes STMTFILE and HTMLFILE
  TRANREPT  SORT TRANFILE by card number where processing date is in the report range, CBTRN03C report

OUTPUT_DIR receives, one record per line with trailing spaces kept: acctdata.txt tcatbal.txt transact.txt
dalyrejs.txt systran.txt statement.txt statement.html tranrept.txt, plus steps.json (return codes) and
sysout/<step>.txt. A step that ends with a return code above 4 stops the cycle, as COND would.
"""
import argparse
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from files import (  # noqa: E402
    DALYREJS_LEN, DALYTRAN_LEN, HTML_LEN, KSDS, REPORT_LEN, SOURCES, STMT_LEN, TRAN_CARD, TRAN_PROC_DATE,
)


def read_lines(path, length):
    """Records of a text data set, CR stripped, padded or cut to the record length."""
    if not path.exists():
        return []
    out = []
    for raw in path.read_bytes().split(b"\n"):
        raw = raw.rstrip(b"\r")
        if not raw:
            continue
        extra = raw[length:]
        if extra.strip():
            raise SystemExit(f"{path.name}: record longer than {length}: {raw!r}")
        out.append(raw[:length].ljust(length))
    return out


def write_fixed(path, records):
    path.write_bytes(b"".join(records))


def read_fixed(path, length):
    data = path.read_bytes() if path.exists() else b""
    if len(data) % length:
        raise SystemExit(f"{path.name}: {len(data)} bytes is not a multiple of {length}")
    return [data[i:i + length] for i in range(0, len(data), length)]


def write_lines(path, records):
    path.write_bytes(b"".join(r + b"\n" for r in records))


class Cycle:
    def __init__(self, bin_dir, work, out, clock):
        self.bin = pathlib.Path(bin_dir)
        self.work = work
        self.out = out
        self.steps = []
        (out / "sysout").mkdir(parents=True, exist_ok=True)
        self.env = dict(os.environ, COB_LIBRARY_PATH=str(self.bin), COB_CURRENT_DATE=clock,
                        COB_SET_TRACE="0", LC_ALL="C")

    def ksds(self, name):
        return str(self.work / f"{name}.ksds")

    def run(self, step, program, dd, args=(), stdin=None):
        env = dict(self.env)
        for key, value in dd.items():
            env[f"DD_{key}"] = str(value)
        proc = subprocess.run([str(self.bin / program), *args], env=env, cwd=self.work,
                              input=stdin, capture_output=True)
        log = self.out / "sysout" / f"{step}.txt"
        with log.open("ab") as fh:
            fh.write(f"--- {program} {' '.join(args)} rc={proc.returncode}\n".encode())
            noise = b"Warning: program compiled against libxml"
            fh.write(b"".join(l for l in (proc.stdout + proc.stderr).splitlines(True) if not l.startswith(noise)))
        self.steps.append({"step": step, "program": program, "rc": proc.returncode})
        if proc.returncode < 0 or proc.returncode > 4:
            raise StepFailed(step, program, proc.returncode)
        return proc.returncode

    def load(self, step, name, records):
        """IDCAMS DEFINE + REPRO: an indexed file built from records."""
        for stale in self.work.glob(f"{name}.ksds*"):
            stale.unlink()
        seq = self.work / f"{name}.load"
        write_fixed(seq, records)
        self.run(step, f"L-{name}", {"SEQ": seq, "KSDS": self.ksds(name)})

    def unload(self, step, name):
        length = KSDS[name][0]
        seq = self.work / f"{name}.unload"
        self.run(step, f"U-{name}", {"SEQ": seq, "KSDS": self.ksds(name)})
        return read_fixed(seq, length)


class StepFailed(Exception):
    def __init__(self, step, program, rc):
        super().__init__(f"{step}: {program} ended with return code {rc}")
        self.step, self.program, self.rc = step, program, rc


def tran_key(rec):
    return rec[:16]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bin")
    ap.add_argument("input")
    ap.add_argument("output")
    ap.add_argument("--date", default="2022-07-18", help="business date of the run (INTCALC PARM)")
    ap.add_argument("--report-from", default="2022-01-01")
    ap.add_argument("--report-to", default="2022-07-06")
    a = ap.parse_args()

    src, out = pathlib.Path(a.input), pathlib.Path(a.output)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    # Indexed files (Berkeley DB) stay on local temp storage: shared and network file systems (a macOS
    # bind mount, some persistent volumes) do not give BDB the locking it needs.
    work = pathlib.Path(tempfile.mkdtemp(prefix="cycle-"))
    clock = a.date.replace("-", "/") + " 23:00:00"
    c = Cycle(a.bin, work, out, clock)
    result = {"date": a.date, "report": [a.report_from, a.report_to], "completed": False}
    if not read_lines(src / "acctdata.txt", KSDS["ACCTFILE"][0]):
        # CBSTM03A ends with a storage violation on a night without accounts: there is no defined behavior.
        raise SystemExit("acctdata.txt has no account: a night needs at least one (CardDemo's statement "
                         "program CBSTM03A crashes without one, so that case has no defined result)")
    try:
        for name, fname in SOURCES.items():
            c.load("LOAD", name, read_lines(src / fname, KSDS[name][0]))
        c.load("LOAD", "TRANFILE", read_lines(src / "transact.txt", KSDS["TRANFILE"][0]))
        # Empty sequential data sets the jobs allocate as NEW.
        for name in ("DALYREJS", "SYSTRAN", "STMTFILE", "HTMLFILE", "TRANREPT"):
            (work / name).write_bytes(b"")

        # POSTTRAN
        write_fixed(work / "DALYTRAN", read_lines(src / "dailytran.txt", DALYTRAN_LEN))
        c.run("POSTTRAN", "CBTRN02C", {
            "DALYTRAN": work / "DALYTRAN", "TRANFILE": c.ksds("TRANFILE"), "XREFFILE": c.ksds("XREFFILE"),
            "DALYREJS": work / "DALYREJS", "ACCTFILE": c.ksds("ACCTFILE"), "TCATBALF": c.ksds("TCATBALF"),
        })

        # TRANREPT's REPROC backs TRANSACT up; COMBTRAN reads that backup with SYSTRAN.
        backup = c.unload("BACKUP", "TRANFILE")

        # INTCALC
        c.run("INTCALC", "PARMDRV", {
            "TCATBALF": c.ksds("TCATBALF"), "XREFFILE": c.ksds("XREFFILE"), "ACCTFILE": c.ksds("ACCTFILE"),
            "DISCGRP": c.ksds("DISCGRP"), "TRANSACT": work / "SYSTRAN",
        }, args=("CBACT04C", _parm_date(a.date)))
        systran = read_fixed(work / "SYSTRAN", 350)

        # COMBTRAN: SORT FIELDS=(TRAN-ID,A) over backup + systran, REPRO into the cluster.
        combined = sorted(backup + systran, key=tran_key)
        c.load("COMBTRAN", "TRANFILE", combined)

        # CREASTMT: SORT FIELDS=(263,16,CH,A,1,16,CH,A), OUTREC FIELDS=(1:263,16,17:1,262,279:279,50).
        trans = c.unload("CREASTMT", "TRANFILE")
        card0, clen = TRAN_CARD
        by_card = sorted(trans, key=lambda r: (r[card0:card0 + clen], r[:16]))
        trxfl = [(r[262:278] + r[0:262] + r[278:328]).ljust(350) for r in by_card]
        c.load("CREASTMT", "TRXFL", trxfl)
        c.run("CREASTMT", "CBSTM03A", {
            "TRNXFILE": c.ksds("TRXFL"), "XREFFILE": c.ksds("XREFFILE"), "ACCTFILE": c.ksds("ACCTFILE"),
            "CUSTFILE": c.ksds("CUSTFILE"), "STMTFILE": work / "STMTFILE", "HTMLFILE": work / "HTMLFILE",
        })

        # TRANREPT: INCLUDE processing date in range, SORT FIELDS=(TRAN-CARD-NUM,A) (stable: EQUALS).
        d0, dlen = TRAN_PROC_DATE
        lo, hi = a.report_from.encode(), a.report_to.encode()
        daily = sorted((r for r in trans if lo <= r[d0:d0 + dlen] <= hi), key=lambda r: r[card0:card0 + clen])
        write_fixed(work / "TRANDALY", daily)
        (work / "DATEPARM").write_bytes((a.report_from + " " + a.report_to).ljust(80).encode())
        c.run("TRANREPT", "CBTRN03C", {
            "TRANFILE": work / "TRANDALY", "CARDXREF": c.ksds("XREFFILE"), "TRANTYPE": c.ksds("TRANTYPE"),
            "TRANCATG": c.ksds("TRANCATG"), "DATEPARM": work / "DATEPARM", "TRANREPT": work / "TRANREPT",
        })

        write_lines(out / "acctdata.txt", c.unload("UNLOAD", "ACCTFILE"))
        write_lines(out / "tcatbal.txt", c.unload("UNLOAD", "TCATBALF"))
        write_lines(out / "transact.txt", c.unload("UNLOAD", "TRANFILE"))
        write_lines(out / "dalyrejs.txt", read_fixed(work / "DALYREJS", DALYREJS_LEN))
        write_lines(out / "systran.txt", systran)
        write_lines(out / "statement.txt", read_fixed(work / "STMTFILE", STMT_LEN))
        write_lines(out / "statement.html", read_fixed(work / "HTMLFILE", HTML_LEN))
        write_lines(out / "tranrept.txt", read_fixed(work / "TRANREPT", REPORT_LEN))
        result["completed"] = True
    except StepFailed as exc:
        result["failed"] = {"step": exc.step, "program": exc.program, "rc": exc.rc}
    result["steps"] = c.steps
    (out / "steps.json").write_text(json.dumps(result, indent=1) + "\n")
    shutil.rmtree(work)
    print(json.dumps({k: result[k] for k in ("completed", "failed") if k in result}))
    return 0 if result["completed"] else 1


def _parm_date(date):
    """INTCALC.jcl passes PARM='2022071800': the business date (YYYYMMDD) and two digits."""
    return date.replace("-", "") + "00"


if __name__ == "__main__":
    sys.exit(main())
