# 20261215_Integrated_Book_to_Video_Pipeline: Architecture

This file describes the system **as built** ([AGENTS.md](../AGENTS.md#workflow-three-sizes-of-change)); plans go in [ROADMAP.md](ROADMAP.md). Keep section numbers stable, because other files cite them.

## 1. Overview

The repository holds two working projects, a shared contract and the orchestrator ([ADR 0001](decisions/0001-one-repository-for-book-and-video.md)).

| Folder | Holds | Its own guide |
|---|---|---|
| `book/` | `puzzlebook`: a niche to a print-ready Amazon KDP book, and the video pack | [book architecture](../book/docs/ARCHITECTURE.md) |
| `video/` | `kdp_longform`: a video pack to a YouTube video | [video architecture](../video/docs/ARCHITECTURE.md) |
| `contract/` | `pack_contract`: the one parser and data classes of the video pack. Standard library only ([ADR 0005](decisions/0005-run-b-shared-contract-held-cases-and-sync.md)) | This file |
| `src/factory/` | The orchestrator. `factory sync --book <slug>` writes the pack, then imports it | This file |

- **Flow:** `book/` writes a video pack under `book/out/<slug>/`. `video/` copies it in with `import-book`. The owner runs both steps.

## 2. Components

This table covers `src/factory/` only. Each member keeps its own layer or module rule.

Layered after Clean Architecture (Robert C. Martin). **The Dependency Rule:** source code dependencies point only inward. Nothing in an inner layer may name anything in an outer layer: not a class, function, variable or data format. Data crosses a boundary in a simple structure the inner layer defines, and the inner layer declares an interface (a port) that the outer layer implements.

| Layer (inner to outer) | Folder (python-uv) | May import |
|---|---|---|
| Entities | `src/<package>/domain/` | nothing else |
| Use cases | `src/<package>/application/` | domain |
| Interface adapters | `src/<package>/adapters/` | domain, application |
| Frameworks and drivers | `src/<package>/infrastructure/` | all of the above |

`src/<package>/main.py` is the composition root: the only place that builds concrete classes and wires them together. The python-uv gate enforces the table (`tests/test_architecture.py`).

### 2.1 Entities (domain)

`domain/sync.py`: the outcome of each step and the exit status of a sync (0 ok, 3 some cases held, 1 failed). `domain/approval.py`: proposals, batches, receipts. `domain/stages.py`: the stage list and the stale rule.

### 2.2 Use cases (application)

`application/sync_book.py`: runs the pack writer, then the importer, and builds the report. `application/ports.py` holds the two ports. `application/approve.py` and `approve_batch.py`: propose, answer and apply approvals, one at a time or as a batch ([ADR 0007](decisions/0007-lean-workflow.md)). `application/stage_status.py`: reports each stage of a book as done, stale or missing.

### 2.3 Interface adapters

`adapters/console_report.py`: prints the sync report and the stage table. `adapters/approve_command.py`: `factory approve`.

### 2.4 Frameworks and drivers (infrastructure)

`infrastructure/child_processes.py`: runs `puzzlebook video-pack` and `kdp_longform import-book --sync` as child processes. The factory never opens the book database. `infrastructure/stage_files.py` reads file times for `factory status`, and `approval_files.py` holds the approval files.

## 3. Data and stored formats

One uv workspace joins `contract/`, `book/` and `video/`, with one lockfile (`uv.lock`), one `.venv` and Python 3.13 or later. `.\check.ps1` runs the root checks, then each member's gate from its own folder.

Git does not track these folders. Back them up separately.

| Folder | Data |
|---|---|
| `book/puzzlebook.db`, `book/backups/` | The book database and its copies |
| `book/out/`, `book/previews/`, `book/research/inbox/` | Exports, review copies, saved pages and screenshots |
| `book/tools/comfy/` | The local image model. Its Python environment is not built here yet |
| `video/input/`, `video/output/`, `video/cache/` | Books, fonts, audio, models, renders and caches |
| `video/cases/*/art/` | Generated case art |
| `video/work/` | Temporary files, the HyperFrames install (`hf_cold`) and the voice environment (`voice_env`) |

## 4. Security and privacy

Each member validates its own untrusted input (model replies, video packs, scripts). The domain rules are in [AGENTS.md](../AGENTS.md#domain-rules-non-negotiable). The command guard for both members is in `.claude/hooks/`. It is the only copy, and it runs only in a session started at the root ([ADR 0004](decisions/0004-guards-at-the-root-only.md)).
