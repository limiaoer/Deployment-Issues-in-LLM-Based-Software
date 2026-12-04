# Provenance and Packaging Scope

This directory packages the standalone, credential-free data collection software used in the empirical study **"An Empirical Study of Deployment Issues in LLM-Based Software."**

## Component Overview

- `collect.py`: Command-line entry point providing credential diagnostics (`doctor`) and bounded or full-frame execution for GitHub, Stack Overflow, or both sources.
- `src/collection_collectors/github.py`: Repository-level GitHub issue and comment collector covering the eight studied open-source projects, with adaptive date-window splitting when a monthly Search API slice exceeds 1,000 results.
- `src/collection_collectors/stackoverflow.py`: Dual-channel Stack Overflow collector (`terms-v2`) executing quarterly slices across text entities (`title` and `body`) and manually reviewed tags, caching raw API pages with SHA-256 verification, deduplicating by `question_id`, and enriching full answers and comments.
- `config/study.yaml`, `config/repositories.yaml`, `config/stackoverflow_terms_v2.yaml`, and `config/stackoverflow_reviewed_tags.json`: Formal study window (`2024-01-01` to `2026-06-30`, snapshot `2026-07-24`), target repository frame, 42 LLM text entities, and 17 independently reviewed Stack Overflow tags.
- `stackoverflow_query_summary.csv`: Pre-deduplication return counts and fetched page counts across all 101 logical Stack Overflow queries (`84` text-entity queries and `17` tag queries).

## Clean-Room Packaging Guarantees

This public package includes only standalone CLI/collector code and frozen retrieval configurations:
- Relative manifest and output paths are resolved locally under `collection/data/raw/` and `collection/state/manifests/` (both excluded via `.gitignore`).
- Completed compressed shards use snapshot-, cap-, and comment-mode-aware filenames and are treated as immutable to prevent accidental overwrites.
- No API tokens, local `.env` files, cached API responses, runtime logs, or process state files are included in version control.
