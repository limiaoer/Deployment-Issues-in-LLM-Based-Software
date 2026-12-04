# GitHub and Stack Overflow Data Collectors

This directory contains the standalone, credential-safe data collection package for the study **"An Empirical Study of Deployment Issues in LLM-Based Software."** It provides the collectors and frozen search configurations used to retrieve the study corpus (`2024-01-01` to `2026-06-30`, snapshot date `2026-07-24`), without bundling API credentials, raw response caches, or runtime state files.

---

## Overview

- **GitHub Collector (`src/collection_collectors/github.py`):**
  - Covers the **8 open-source repositories** defined in `config/repositories.yaml` across four architectural roles (inference serving infrastructure, LLM application frameworks, complete LLM applications, and edge/cross-platform runtimes).
  - Queries the GitHub Search API by monthly creation windows (`is:issue`, excluding pull requests) without filtering on issue labels, open/closed state, or maintainer responses.
  - Automatically bisects any date window exceeding GitHub's 1,000-result Search API limit, paginates repository issue comments with resumable checkpoints, writes compressed `.jsonl.gz` shards atomically, and reuses completed immutable shards. In full-frame runs, issue timeline enrichment is deferred until post-screening.
- **Stack Overflow Collector (`src/collection_collectors/stackoverflow.py`):**
  - Implements the dual-channel **`terms-v2`** retrieval frame defined in `config/stackoverflow_terms_v2.yaml` and `config/stackoverflow_reviewed_tags.json`.
  - Executes **101 logical queries** across 10 calendar quarters (`2024-Q1` to `2026-Q2`):
    1. `text_entity` channel: **42 LLM entities** queried independently in `title` and `body` via `/2.3/search/advanced` (`84` logical queries).
    2. `expanded_tag` channel: **17 independently reviewed tags** queried via `/2.3/questions` (`17` logical queries).
  - Caches every raw API response page with SHA-256 hashes, deduplicates matched questions by `question_id`, records all matched channels/queries under `terms_v2_retrieval`, and enriches each unique question with full answers, question comments, and answer comments.
- **Pre-Deduplication Query Summary (`stackoverflow_query_summary.csv`):**
  - Archives the pre-deduplication hit counts (`total_returned`) and fetched API page counts (`pages_fetched`) across the 10 quarterly slices for every one of the 101 logical Stack Overflow queries (`17` `expanded_tag` rows + `84` `text_entity` rows), prior to `question_id` deduplication (`4,474` unique questions).

---

## Environment & Setup

Requires **Python 3.11 or later**.

```bash
cd collection
python -m venv .venv
# Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# Linux / macOS:        source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Open `.env` in a local editor and configure your credentials:
- `GITHUB_TOKEN`: **Required** for GitHub collection.
- `STACKEXCHANGE_KEY`: **Optional** for public Stack Overflow requests, though omitting it results in a lower anonymous daily quota.

> **Credential Safety:** Never place real tokens or API keys in command-line arguments, source files, YAML/JSON configs, or Git commits. `.env` is excluded via `.gitignore`, and this repository contains no real credentials.

---

## Usage

Run all commands from the `collection/` directory:

```bash
# Check credential presence and API validity safely (prints status only, never secret values)
python collect.py doctor

# Bounded connectivity test: up to 20 issues per GitHub repo, or 20 deduplicated SO questions
python collect.py github --max-items 20
python collect.py stackoverflow --max-items 20

# Collect the complete configured study frame (GitHub + Stack Overflow)
python collect.py all

# Collect a specific GitHub repository only
python collect.py github --repo vllm-project/vllm

# Re-assemble Stack Overflow outputs purely from cached raw API pages without network calls
python collect.py stackoverflow --cache-only
```

### Output Locations and Semantics

- Default study dates (`2024-01-01` to `2026-06-30`), `snapshot_date` (`2026-07-24`), repositories, and Stack Overflow query vocabularies are stored in `config/`.
- Raw outputs are written to `data/raw/github/<owner>__<repo>/` and `data/raw/stackoverflow/snapshot-<date>/`.
- Collection run manifests are written to `state/manifests/github_collection.json` and `state/manifests/stackoverflow_collection.json`.
- Output shard filenames encode the date range, snapshot date, item cap (`full` vs. `cap<N>`), and comment mode. Completed `.jsonl.gz` shards are treated as immutable and will not be overwritten by subsequent runs.
- `--max-items` caps each individual repository on GitHub; on Stack Overflow it caps the number of deduplicated questions enriched after running the retrieval queries (raw query pages remain cached to preserve retrieval auditability).

---

## Verification

Verify Python syntax, CLI configuration, and local credential status:

```bash
python -m compileall collect.py src
python collect.py --help
python collect.py doctor
```
