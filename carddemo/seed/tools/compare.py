"""Run ./run-batch on every example and compare with the mainframe's outputs, data set by data set."""
import json, pathlib, shlex, subprocess, sys
OUTPUTS = ["acctdata.txt", "tcatbal.txt", "transact.txt", "dalyrejs.txt", "systran.txt",
           "statement.txt", "statement.html", "tranrept.txt"]
MASKS = {"transact.txt": [(298, 6), (324, 6)], "systran.txt": [(298, 6), (324, 6)]}
def masked(line, spans):
    b = bytearray(line)
    for off, n in spans:
        b[off:off + n] = b"#" * min(n, max(0, len(b) - off))
    return bytes(b)
examples, work, cmd = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2]), sys.argv[3]
ok = total = 0
for ex in sorted(p for p in examples.iterdir() if p.is_dir()):
    p = json.loads((ex / "params.json").read_text())
    out = work / ex.name
    r = subprocess.run(shlex.split(cmd) + [str(ex / "input"), str(out), "--date", p["date"],
                       "--report-from", p["report_from"], "--report-to", p["report_to"]],
                       capture_output=True, text=True, timeout=300)
    if r.returncode:
        print(f"{ex.name}: run-batch exit {r.returncode}: {r.stderr[-300:]}")
    for name in OUTPUTS:
        total += 1
        g, c = ex / "expected" / name, out / name
        if not c.exists():
            print(f"{ex.name}/{name}: missing"); continue
        gl, cl = g.read_bytes().split(b"\n"), c.read_bytes().split(b"\n")
        spans = MASKS.get(name, [])
        bad = next((i for i, (a, b) in enumerate(zip(gl, cl)) if masked(a, spans) != masked(b, spans)), None)
        if len(gl) != len(cl):
            print(f"{ex.name}/{name}: {len(cl) - 1} records, expected {len(gl) - 1}")
        elif bad is not None:
            a, b = gl[bad], cl[bad]
            col = next((j for j in range(min(len(a), len(b))) if a[j] != b[j]), min(len(a), len(b)))
            print(f"{ex.name}/{name}: record {bad + 1} differs at byte {col + 1}\n  expected: {a[max(0, col - 30):col + 50]!r}\n  got:      {b[max(0, col - 30):col + 50]!r}")
        else:
            ok += 1
print(f"{ok}/{total} data sets identical to the mainframe")
