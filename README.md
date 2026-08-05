# Deployment Issues in LLM-Based Software

Research artifact for the manuscript **“An Empirical Study of Deployment Issues in LLM-Based Software.”** This repository contains the released annotations, aggregate analysis tables, publication figures, taxonomy tables, and credential-safe GitHub/Stack Overflow collection code.

The study examines deployment issues reported between **2024-01-01 and 2026-06-30**. It covers eight GitHub repositories and a Stack Overflow retrieval frame.


## Repository structure

```text
.
├── annotation/
│   ├── prevalence/          # Phase 1 labels and quarterly RQ1 counts
│   ├── summary/             # Canonical Phase 1 and Phase 2 annotation exports
│   ├── deployment_form/     # Additional deployment-form review data
│   ├── root_cases/          # Root-cause cases and association tables
│   └── fix_strategy/        # Repair evidence and root-to-fix tables
├── collection/              # Standalone GitHub and Stack Overflow collectors
├── picture/                 # Publication figures 
└── tables/                  # Taxonomy and codebook tables in PDF format
```


## Core schema and conventions

| Field | Meaning |
|---|---|
| `case_id` | Stable repository-local identifier: `github:<owner/repo>#<number>:0` or `stackoverflow:<question_id>:0`. |
| `source` | `github` or `stackoverflow`. |
| `source_url` | Public source record used for traceability. |
| `defect_type_l1` | Primary deployment-stage category used in the final analysis. |
| `defect_type_l2` | Primary symptom category nested under the stage. |
| `root_cause_primary` | Primary root-cause category; `unknown` when evidence is insufficient. |
| `root_cause_confidence` | `Confirmed`, `Supported`, `Inferred`, or `Unknown`. |
| `fix_strategy_primary` | Primary repair category; `no_fix` when no repair is documented. |
| `fix_evidence` | Strength/status of repair evidence. |
| `resolution_status` | Observed issue outcome at the study snapshot. |
| `*_evidence_ids` | References to evidence items in the original annotation context. |
| `inclusion_probability` | Probability that a record entered the detailed corpus. |
| `analysis_weight` | Inverse-probability analysis weight. |



## Quick start: read the released data

Only Python's standard library is required for these examples.

```python
import json
from pathlib import Path

path = Path("annotation/summary/phase2_annotation_summary.jsonl")
with path.open(encoding="utf-8") as stream:
    cases = [json.loads(line) for line in stream if line.strip()]

print(len(cases))  # 4000
print(cases[0]["defect_type_l1"])
```

```python
import csv
from pathlib import Path

path = Path("annotation/prevalence/quarterly_counts.csv")
with path.open(encoding="utf-8", newline="") as stream:
    quarterly_counts = list(csv.DictReader(stream))

print(quarterly_counts[0])
```

## Re-run data collection

The standalone collectors in [`collection/`](collection/) require Python 3.11 or later. They read secrets from a local `.env` file and never require credentials to be placed in source code or YAML.

```powershell
cd collection
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env locally, then verify credential status without printing secrets:
python collect.py doctor
```

Run a bounded connectivity check before a full collection:

```powershell
python collect.py github --max-items 20
python collect.py stackoverflow --max-items 20
```

Run the complete configured frame:

```powershell
python collect.py all
```

The default repositories, date window, snapshot date, and Stack Overflow search frame are defined in [`collection/config/`](collection/config/). New raw outputs are written below `collection/data/raw/`, and run manifests below `collection/state/manifests/`; both are excluded from version control. See [`collection/README.md`](collection/README.md) and [`collection/PROVENANCE.md`](collection/PROVENANCE.md) for collector details.

> **Credential safety:** copy `collection/.env.example` to `.env`, keep `.env` local, and never commit API keys. The repository contains no GitHub or Stack Exchange API key.


## Citation

Until a DOI or final bibliographic record is available, cite the manuscript and this repository separately. A provisional manuscript citation is:

```bibtex
@misc{li2026deploymentissues,
  title  = {An Empirical Study of Deployment Issues in LLM-Based Software},
  author = {Li, Miaoer and Huang, Zhiqiu and Yang, Wenhua and Xie, Jian and Li, Weiwei and Yu, Yaoshen},
  year   = {2026},
  note   = {Manuscript and accompanying research artifact}
}
```

Replace this entry with the publisher-provided citation and archived artifact DOI when they become available.
