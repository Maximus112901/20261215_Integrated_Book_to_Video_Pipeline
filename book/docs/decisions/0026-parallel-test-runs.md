# ADR 0026: Run the gate's tests in parallel with pytest-xdist

Status: accepted (owner approved on 2026-11-28). Date: 2026-11-28.

## Context
The gate (`scripts/check.py`) took about 3.4 minutes on 2026-11-28: `ruff check` 0.3 s, `ruff format --check` 0.3 s, pytest 202 s for 797 tests. pytest runs one test at a time on a PC with 16 logical processors. The slowest tests build real PDFs. The `slice` skill asked for the gate more than once per change. NFR-8 asks for tests; nothing asks for a slow gate.

## Decision
Add `pytest-xdist` (3.8.0, MIT [78]) to the `dev` dependency group and run the gate's pytest step with `-n auto`, which starts one worker process per physical CPU core [75] (8 on this PC). A test that fails only in parallel is a shared-state bug: its isolation is fixed, and it is not marked to run alone. The package is not imported by `puzzlebook/`. It runs local worker processes, so ADR 0008 (no external calls by the app) is unaffected.

## Alternatives rejected
- **Only run the gate less often:** still worth doing (the `slice` skill change), but each run stays 3.4 minutes.
- **Remove or skip the PDF tests:** they check print correctness (NFR-1); the project forbids weakening a test to pass the gate.
- **`-n logical` (16 workers):** it needs the extra `psutil` package [75]; not measured.

## Trade-off accepted
One more development dependency. Tests must not share fixed paths or process state. Module-scoped fixtures may be built once per worker. Output order differs between runs.

## Measured (2026-11-28, one PC)
Three full gate runs in a row after the change: 53.6 s, 56.6 s and 79.1 s, each 797 passed, against 202 s of pytest alone before. The one warning (a Starlette deprecation) now prints once per worker. The hook tests, which the gate does not run, passed (215).

## Sources and gaps
[75] distribution and `-n auto`; [76] limitations: every worker must collect the same tests in the same order, and `-s` and `--pdb` do not work; a session fixture runs once in each worker that needs it; [77] tests that modify global state or rely on order can turn flaky in parallel; [78] version and licence; [79] a study of 201 commits fixing flaky tests in 51 projects names concurrency and test-order dependency among the three most common causes.

Gaps: [79] studies Apache Software Foundation projects, mostly not Python, so it is a loose analogue and argues for caution rather than for this tool. No source gives the speed-up; the figures above are ours. Three passing runs do not show that no test is order dependent. The run times vary widely and the cause was not looked into.
