# CardDemo: off the mainframe by morning

## The use case, in plain words

Every night, a card issuer's mainframe posts the day's card transactions, charges interest and prints
customer statements. The code is 40-year-old COBOL, and the people who wrote it are retiring. Moving it
to a modern platform is one of the most expensive and risky projects a bank runs. The hard part is not
translating the code. It is proving that the new system produces **exactly** the same money, to the cent.

This demo hands that job to a **team of AI agents with nobody in charge**, running on Agensh inside the
bank's own OpenShift cluster. Every agent gets the same instructions. They split the work themselves:

- one reads the old code;
- one decodes the data;
- one rebuilds posting and interest;
- one writes statements;
- one tests;
- one reviews.

Every change is checked against the original COBOL, which keeps running beside them as the source of
truth. The audience watches three things:

- a live score, "N of 2,000 checks identical to the mainframe", for a team against a single agent;
- the moments when one agent's discovery changes the others' work;
- a final side-by-side run that shows zero differences.

The codebase is [AWS CardDemo](https://github.com/aws-samples/aws-mainframe-modernization-carddemo)
(Apache-2.0), the public sample the industry uses for mainframe modernization. The full demo design,
including the audience, the running order, the OpenShift architecture and the risks, is in
[`docs/DESIGN.md`](../docs/DESIGN.md).

## Status

| Phase | State |
|---|---|
| 0. Oracle + single-agent calibration | **Oracle done** (below). The first 90-minute calibration stopped after 10 minutes: the model gateway answered `429 token budget exhausted`, because the key's quota was shared with another run. It must be rerun on a key with its own budget |
| 1. Agensh task pack (issue #1, skill pack, 1 vs 16 runs) | Not started |
| 2. OpenShift (task image, skills runtime on Kubernetes, Tekton scoring, security fixes) | Not started |
| 3. Mission Control dashboard + dual-run finale | Not started |
| 4. Rehearsals + recorded backup | Not started |

Only the nightly batch has an oracle so far. The screens, the data migration and the deployment gauges
in the design still need theirs.

## Layout

| Path | What it is | Who sees it |
|---|---|---|
| `reference/` | The golden master: GnuCOBOL build of the CardDemo batch, the nightly-cycle runner, scenario generator, recorder, scorer | Scorer only. Agents get `run-cobol` (the runner), never the scenarios or golden outputs |
| `calibration/` | Single-agent calibration rig: agent image, workspace (prompt, tools, examples), driver, snapshot scorer | — |
| `proof/` | `impact.py` (customer impact of a rebuild: wrong balances, over/undercharged, money in error) and `proof.py` (the proof page: stat tiles, where it shows up, one customer's statement, mainframe vs rebuild) | Audience |
| `pack/prompts/` | The task's texts for Agensh: the brief (issue #1), the worker role's parts (requirements, work cycle, delivery), the tester's parts | Agents |
| `images/` | `Containerfile.task` (Java 21 + the COBOL behind `run-cobol`: the base of every worker image) and `Containerfile.score` (JDK only, no COBOL) | — |
| `seed/` | `make_seed.sh`: the team's starting repository (issue #1 as README, CardDemo sources, example nights with the mainframe's outputs, `tools/check-examples`) | Agents |

## The reference (`reference/`)

| File | Role |
|---|---|
| `Containerfile` | Debian trixie with GnuCOBOL 3.2 and Python |
| `build.sh` | Compiles the 12 batch programs, the z/OS service stubs, `PARMDRV` and the REPRO utilities. Options are `-std=ibm -fbinary-truncate -fsign=EBCDIC` |
| `files.py` | Record lengths and keys of every data set, from the copybooks and SELECTs |
| `gen_utils.py` | Generates the load and unload utilities (IDCAMS REPRO) for each indexed file |
| `PARMDRV.cbl` | Passes a JCL `PARM` (halfword length + text) to a program with `PROCEDURE DIVISION USING` |
| `cycle.py` | The nightly cycle, following the JCL: POSTTRAN, INTCALC, COMBTRAN, CREASTMT, TRANREPT, including the DFSORT steps between them |
| `gen_scenarios.py` | Seeded generator of days of data that exercise each business rule |
| `record.py` | Runs every scenario through the COBOL to give the golden outputs |
| `score.py` | Diffs a rebuild against the golden outputs. A check is one output data set of one scenario; 250 scenarios × 8 data sets = 2,000 checks |
| `stubs/` | `CEE3ABD`, `COBDATFT`, `MVSWAIT`, copied from FORGE (see `NOTICE`) |

How to run it (Podman; CardDemo checked out at commit `59cc6c2`):

```sh
podman build -t carddemo-reference:local -f carddemo/reference/Containerfile carddemo/reference
python3 carddemo/reference/gen_scenarios.py SCEN --count 250 --seed <secret>
podman run --rm --network none -v CARDDEMO/app:/src:ro -v $PWD/carddemo/reference:/ref:ro -v WORK:/c \
  carddemo-reference:local sh -c 'sh /ref/build.sh /src /ref /tmp/bin && python3 /ref/record.py /tmp/bin /c/SCEN /c/GOLDEN'
python3 carddemo/reference/score.py GOLDEN SCEN --run "./run-batch"   # in a JDK-only image
```

### Deviations from z/OS, all deliberate

- **CBSTM03A lines 266–291** walk the PSA, TCB and TIOT control blocks only to DISPLAY job and DD names.
  Off the mainframe that dereferences address 0, so those lines are commented out. No output file
  depends on them.
- **CUSTREC.cpy** indents with tab characters, which push its PICTURE clauses past column 72. Those
  lines are re-indented to match `CVCUS01Y`.
- **The clock** is pinned with `COB_CURRENT_DATE` to 23:00:00 on the business date. The fraction of a
  second in `TRAN-ORIG-TS` and `TRAN-PROC-TS` still comes from the system clock, so the scorer masks those
  bytes (offsets 298–303 and 324–329).
- **SORT with equal keys** is stable, as with `EQUALS`.
- **Indexed files** are Berkeley DB clusters on local temp storage.

### Limits of the original that scenarios stay inside

- One card per account. CBACT04C reads the card xref through a unique alternate key on the account.
- At most 10 transactions per card and 51 cards per statement run (`OCCURS 10`, `OCCURS 51` in CBSTM03A).
  Past that, the COBOL overwrites storage.
- No day without accounts: CBSTM03A then ends with a storage violation.
- CBEXPORT and CBIMPORT do not compile (`EXPORT-SEQUENCE-NUM` is not defined), so they are out of scope.

### What one word costs (`docs/proof-one-word.html`)

With `COMPUTE ... ROUNDED` in place of the truncating `COMPUTE` in CBACT04C, over the 250 hidden nights:
- 1,950 of 4,211 customers (46%) end with a wrong balance, 1,875 of them overcharged;
- 2,124 statements are wrong;
- the total error is $23.44, about 1.2 cents per affected customer. Each error is far too small for a
  reconciliation threshold to catch, and it is systematic.

### Validation

- Re-recording reproduces the golden master: 2,000/2,000.
- Changing one word, `COMPUTE WS-MONTHLY-INT` to `COMPUTE WS-MONTHLY-INT ROUNDED` in CBACT04C, fails
  116/160 checks on 20 scenarios, and no scenario stays fully identical. A cent of interest ripples into
  the accounts, the transactions, the interest postings, the statements (text and HTML) and the report.
- A rebuild that does nothing useful scores about 1.3%. These are empty reports, which are defined behavior.

### Findings worth a board `FACT` (real, in CardDemo at `59cc6c2`)

1. Interest is truncated, not rounded (`CBACT04C:464`, `COMPUTE` without `ROUNDED`).
2. The fee step is empty (`1400-COMPUTE-FEES`: `* To be implemented`).
3. The sample accounts hold their rate group in the ZIP field and leave the group blank, so every sample
   account falls back to the DEFAULT disclosure group.
4. Reject reason 103 (expired) overwrites 102 (over limit) when both apply.
5. Purchases add to `ACCT-CURR-CYC-CREDIT`, and returns to `...-DEBIT`.
6. CREASTMT's `OUTREC` keeps 50 of the 52 timestamp bytes when it builds the statement work file.
7. Statements hold at most 10 transactions per card.
