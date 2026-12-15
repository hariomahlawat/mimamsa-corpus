# Mimamsa

Mimamsa is an offline legal-research system for Indian military law. It has two parts:

- **Corpus pipeline (Python).** This collects public Acts, rules, regulations and judgments from official
  government and court sources. It preserves them with their provenance and SHA-256 hashes. It then builds a
  signed knowledge release.
- **Offline application (.NET, Windows).** This serves that release on a disconnected machine. It offers exact
  search, a statute reader, case pages, a citation graph and a local-model research assistant. Every answer is
  tied to quoted or discovery-only source passages.

The project brief is [`CLAUDE.md`](CLAUDE.md). The running work log is [`PROGRESS.md`](PROGRESS.md).

> **Status (15 Dec 2026).** Release 1 (Research Edition) **RC-3 is a conditionally accepted technical baseline, not an
> operational release.** Independent acceptance by Codex gave ACCEPT WITH CONDITIONS. Release-media condition 1 is satisfied apart from
> signing. DQ-1, the restricted operating profile and owner authorisation remain open. It is a research aid with **no legal
> review** (AUTH-LEDGER v0). Production signing and operational commissioning are **on hold**. See
> [docs/releases/README.md](docs/releases/README.md).

## Repository layout

| Path | What it holds |
| --- | --- |
| `app/b1/` | **Offline application**, an ASP.NET Core service and browser UI (`src/Mimamsa.Web`, `Mimamsa.Core`, `Mimamsa.Activation`, `Mimamsa.Hybrid`). It also holds tests (`tests/`), end-to-end journeys (`e2e/`) and build and packaging scripts (`build/`; `r1_package.py` builds the R1 offline package) |
| `app/kbuild/` | **Central knowledge build** (`mimamsa_kbuild`). It runs stages S0–S9 from a pinned build spec (`specs/`) to produce a signed knowledge release (MKR) |
| `app/contract/`, `app/importer/`, `app/installer/`, `app/design/` | Data-interchange contract, release importer, Windows installer and UI design tokens |
| `app/poc/` | Proof-of-concept evidence (historical; superseded by `app/b1`) |
| `crawler/`, `pipeline/`, `config/`, `schema/` | Acquisition crawler (allow-listed official sources), processing stages, source configuration and JSON Schemas |
| `tools/`, `scripts/` | Legal-audit kit, Hugging Face sync and checkpoint scripts, maintenance utilities |
| `legal_knowledge/` | Curated legal-knowledge records and `audit_work/`, the review, acquisition and assurance evidence of each cycle |
| `docs/` | Product, architecture, governance, legal-audit policy and operations documentation ([index](docs/README.md)) |
| `docs/ops/r1/` | **Release 1**: candidate records, operator runbook, release notes, defect register, Codex handover, R1.1 register |
| `docs/repository/` | Repository inventory, housekeeping record, branch-retirement plan and [development workflow](docs/repository/DEVELOPMENT_WORKFLOW.md) |
| `tests/` | Python tests for the crawler, pipeline and legal-audit tooling |
| `data/`, `state/`, `reports/`, `snapshots/` | Small tracked manifests and reports only. The corpus itself is not stored here (see below) |

## Where the data lives

| What | Where |
| --- | --- |
| Code, schemas, configuration, tests, documentation and review records | This GitHub repository (**public**) |
| **Corpus data (central copy)**: raw files, metadata, text, relations and manifests | Hugging Face dataset `hariomahlawat/mimamsa-corpus` (**private**), governed by [ADR-0004](docs/governance/CORPUS_REPOSITORY_GOVERNANCE.md) |
| Secondary raw-file copy | Branch `raw-data` of this repository. This repository is public, so that branch is public too (see the housekeeping record) |
| Restricted or protected evaluation material | **Never** in this repository. It is held offline under local custody |

## Building and testing

**Requirements:**
- Python 3.11 or later (`requirements.txt` is pinned);
- .NET SDK 10 for `app/b1`;
- PostgreSQL for the application tests that need a database;
- Windows for the packaging and installer steps.

Crawler and pipeline. Do not run a real download without owner approval (see `CLAUDE.md`):

```bash
python -m venv .venv && .venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python -m crawler.cli dry-run
```

```bash
.venv/bin/python -m pytest tests
```

Knowledge build (`app/kbuild/README.md` describes the stages and specs):

```bash
cd app/kbuild && python -m pytest tests
```

Offline application:

```bash
dotnet test app/b1/tests/Mimamsa.Tests
```

```bash
python -I app/b1/build/r1_package.py build --out <package dir> --pdfjs-dist <dir> --model <dir> --model-license <file>
```

```bash
python -I app/b1/build/r1_package.py verify --package <package dir>
```

> **Reproducible builds:** check out with `core.autocrlf` set as for the recorded build. The package hashes
> depend on the line endings of the web assets (see
> [the housekeeping record](docs/repository/HOUSEKEEPING_2026-12-15.md#6-identity-reproduction)).

## How work is organised

- `main` is the stable line. It receives a release branch only after independent acceptance and owner authorisation.
- Releases are prepared on `release/<version>` branches and frozen with annotated tags (`r1-rc3-app`, `r1-rc3-corpus`, …).
- Development happens on short-lived topic branches that merge into the next release branch.

The full workflow and its safeguards are in [docs/repository/DEVELOPMENT_WORKFLOW.md](docs/repository/DEVELOPMENT_WORKFLOW.md).

## Boundaries that apply to every contribution

- Fetch only from allow-listed official sources. No login, CAPTCHA, paywall or commercial legal database.
- Never modify raw source files. Every Hugging Face write is versioned, non-destructive and SHA-256 verified.
- Never commit tokens, credentials, restricted material or protected evaluation (holdout) material.
- Admin publication, model output and test results are **not** legal validation. Legal-authority promotion
  (AUTH-LEDGER), production signing and merges to `main` need explicit owner approval.
