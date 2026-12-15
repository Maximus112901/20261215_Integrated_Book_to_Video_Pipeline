# 20261215_Integrated_Book_to_Video_Pipeline: Architecture

This file describes the system **as built** ([AGENTS.md](../AGENTS.md#workflow-three-sizes-of-change)); plans go in [ROADMAP.md](ROADMAP.md). Keep section numbers stable, because other files cite them.

## 1. Overview

TODO: what the system does in a paragraph, and a diagram of the main components if it helps.

- **Flow:** TODO: one line on how data or control moves through the system.
- **Modes:** TODO: local, hosted, parked features. Delete this line if there is only one mode.

## 2. Components

Layered after Clean Architecture (Robert C. Martin). **The Dependency Rule:** source code dependencies point only inward. Nothing in an inner layer may name anything in an outer layer: not a class, function, variable or data format. Data crosses a boundary in a simple structure the inner layer defines, and the inner layer declares an interface (a port) that the outer layer implements.

| Layer (inner to outer) | Folder (python-uv) | May import |
|---|---|---|
| Entities | `src/<package>/domain/` | nothing else |
| Use cases | `src/<package>/application/` | domain |
| Interface adapters | `src/<package>/adapters/` | domain, application |
| Frameworks and drivers | `src/<package>/infrastructure/` | all of the above |

`src/<package>/main.py` is the composition root: the only place that builds concrete classes and wires them together. The python-uv gate enforces the table (`tests/test_architecture.py`).

### 2.1 Entities (domain)

TODO: the business rules that hold whatever the application or UI does. What it must not call: any other layer.

### 2.2 Use cases (application)

TODO: one line per use case: what it orchestrates. It owns the ports (interfaces) it needs, such as repositories and gateways. It must not call adapters or infrastructure.

### 2.3 Interface adapters

TODO: controllers, presenters and gateways that convert between use-case data and external formats, and implement the ports. It must not call infrastructure.

### 2.4 Frameworks and drivers (infrastructure)

TODO: database, web framework, file system, external services. Keep it thin glue; business rules do not belong here.

## 3. Data and stored formats

TODO: where data lives, in what format, and how it is migrated.

## 4. Security and privacy

TODO: what is untrusted, where it is validated, which data leaves the machine and when.
