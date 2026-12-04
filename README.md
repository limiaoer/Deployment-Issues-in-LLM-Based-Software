# Deployment Issues in LLM-Based Software

Replication package for the manuscript **“An Empirical Study of Deployment Issues in LLM-Based Software.”** This repository provides the released Phase 1 and Phase 2 annotations, statistical aggregation tables, publication figures, taxonomy codebooks, and standalone, credential-safe data collection tools for GitHub and Stack Overflow.

The study investigates real-world deployment issues reported between **2024-01-01 and 2026-06-30** (snapshot date **2026-07-24**) across **eight open-source LLM software repositories on GitHub** (`50,283` issues) and a **dual-channel Stack Overflow retrieval frame** (`4,474` deduplicated questions; `54,757` records in total).

---

## 1. Repository Structure

```text
.
├── README.md                                  # Main replication guide (this file)
├── annotation/                                # Released annotations and RQ1–RQ4 analysis tables
│   ├── README.md                              # File-by-file schema and RQ mapping guide
│   ├── summary/
│   │   ├── phase1_annotation_summary.jsonl    # Phase 1 screening labels for all 54,757 records
│   │   └── phase2_annotation_summary.jsonl    # Phase 2 taxonomy annotations for 4,000 sampled cases
│   ├── prevalence/
│   │   ├── master_labels.jsonl                # Master Phase 1 label export (54,757 records)
│   │   └── quarterly_counts.csv               # Quarterly deployment/non-deployment counts (RQ1)
│   ├── deployment_form/
│   │   ├── form_review_case_level.csv         # Reviewed deployment forms for all 4,000 Phase 2 cases
│   │   ├── form_review_changes.csv            # Audit log of v1-to-v2 deployment-form updates (2,993 rows)
│   │   └── form_review_stratified_audit_sample.csv # Stratified manual audit sample (100 cases)
│   ├── root_cases/
│   │   ├── root_cause_coverage_all_4000.csv   # Root-cause × confidence summary across all 4,000 cases
│   │   ├── known_root_cause_cases.csv         # Cases with non-unknown root causes (1,251 cases)
│   │   ├── root_cause_details.csv             # Concise root-cause descriptions and evidence IDs (1,251 rows)
│   │   ├── stage_standardized_residuals.csv   # Root-cause × stage standardized residuals and BH q-values
│   │   ├── confirmed_supported_root_by_form_long.csv    # High-confidence root causes × deployment form
│   │   └── confirmed_supported_root_by_symptom_long.csv # High-confidence root causes × L2 symptom
│   └── fix_strategy/
│       ├── non_no_fix_cases.csv               # Cases with documented repair strategies (756 cases)
│       ├── fix_strategy_details.csv           # Repair descriptions, evidence tiers, and outcomes (756 rows)
│       ├── fix_and_root_evidence_summary.csv  # Evidence span counts and character lengths (756 rows)
│       ├── non_no_fix_unknown_root_cases.csv  # Documented repairs with unknown root causes (107 rows)
│       ├── root_fix_standardized_residuals.csv          # Root-cause × fix standardized residuals (all repairs)
│       ├── adopted_root_cause_to_fix_strategy_long.csv  # Root-cause to adopted/verified fix flows
│       ├── adopted_root_fix_standardized_residuals.csv  # Root-cause × fix residuals (adopted/verified repairs)
│       ├── representative_fix_strategy_evidence.csv     # Representative case excerpts per repair strategy
│       └── representative_root_to_fix_evidence.csv      # Representative excerpts per dominant root-to-fix pair
├── collection/                                # Standalone GitHub & Stack Overflow collection package
│   ├── README.md                              # Collector setup, CLI usage, and output layout
│   ├── PROVENANCE.md                          # Packaging scope and clean-room guarantees
│   ├── collect.py                             # CLI entry point (doctor, github, stackoverflow, all)
│   ├── stackoverflow_query_summary.csv        # Pre-deduplication return counts across all 101 SO queries
│   ├── requirements.txt                       # Python dependencies for data collection
│   ├── pyproject.toml                         # Package metadata (Python >= 3.11)
│   ├── .env.example                           # Local credential template (contains no real API keys)
│   ├── config/
│   │   ├── study.yaml                         # Study date window (2024-01-01..2026-06-30) & snapshot settings
│   │   ├── repositories.yaml                  # 8 studied GitHub repositories and architectural roles
│   │   ├── stackoverflow_terms_v2.yaml        # 42 LLM text entities across 4 categories
│   │   └── stackoverflow_reviewed_tags.json   # 17 independently reviewed Stack Overflow tags
│   └── src/collection_collectors/
│       ├── github.py                          # GitHub Search/Issues/Comments collector
│       └── stackoverflow.py                   # Stack Overflow dual-channel collector
├── picture/                                   # Publication figures (PDF and PNG)
└── tables/                                    # Taxonomy definitions and codebooks (PDF)
```

> **Note on `collection/stackoverflow_query_summary.csv`:** This file reports the **pre-deduplication** total returned post counts (`total_returned`) and fetched API page counts (`pages_fetched`) for each of the **101 logical Stack Overflow queries** (`84` text-entity queries = `42` entities × `2` fields [`title`, `body`], plus `17` tag queries) executed across the 10 quarterly slices (`2024-Q1` to `2026-Q2`). Merging and deduplicating these hits by `question_id` yields the `4,474` unique Stack Overflow questions in Phase 1.

---

## 2. Environment & Setup

### Reading Released Annotations and Tables
Inspecting the JSONL and CSV files under `annotation/` and `collection/stackoverflow_query_summary.csv` requires **only the Python 3 standard library** (`json`, `csv`, `pathlib`)—no third-party packages or API credentials are needed.

### Running the Data Collectors
Re-running live API collection in [`collection/`](collection/) requires **Python 3.11 or later**:

```bash
cd collection
python -m venv .venv
# On Windows (PowerShell): .\.venv\Scripts\Activate.ps1
# On Linux / macOS:        source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Edit `collection/.env` locally to supply your own credentials:
- `GITHUB_TOKEN`: **Required** for GitHub REST/Search API requests.
- `STACKEXCHANGE_KEY`: **Optional** for public Stack Overflow queries, but recommended to obtain standard daily request quotas.

> **Credential Safety:** `collection/.env.example` is an empty template and `collection/.env` is ignored by Git. **No real GitHub or Stack Exchange API keys are included anywhere in this repository.** Never commit `.env` or hardcode secrets into scripts or configuration files.

Verify local credential availability without printing any secret values:

```bash
python collect.py doctor
```

---

## 3. Data Collection

### GitHub Frame (8 Repositories)
Defined in [`collection/config/repositories.yaml`](collection/config/repositories.yaml), covering four LLM software roles:
- **Inference & serving infrastructure:** `vllm-project/vllm`, `sgl-project/sglang`
- **LLM application frameworks:** `langchain-ai/langchain`, `run-llama/llama_index`
- **End-user LLM applications:** `open-webui/open-webui`, `Mintplex-Labs/anything-llm`
- **Edge & cross-platform runtimes:** `ggml-org/llama.cpp`, `mlc-ai/mlc-llm`

The collector queries monthly creation windows (`is:issue`, excluding pull requests without filtering on labels, state, or maintainer responses), recursively bisects any window exceeding GitHub's 1,000-result Search API cap, and paginates all issue comments.

### Stack Overflow Frame (Dual-Channel `terms-v2`: 42 Entities + 17 Tags)
Defined in [`collection/config/stackoverflow_terms_v2.yaml`](collection/config/stackoverflow_terms_v2.yaml) and [`collection/config/stackoverflow_reviewed_tags.json`](collection/config/stackoverflow_reviewed_tags.json):
- **Text-entity channel (`text_entity`):** 42 LLM entities (3 generic terms, 13 model families, 10 providers/APIs, and 16 frameworks/projects) queried separately in `title` and `body` via `/2.3/search/advanced` (`84` logical queries).
- **Reviewed-tag channel (`expanded_tag`):** 17 independently reviewed LLM tags queried via `/2.3/questions` (`17` logical queries).
- **Quarterly execution & deduplication:** Each of the `101` logical queries is partitioned into 10 quarterly slices (`2024-Q1` to `2026-Q2`, `1,010` slice queries total), cached with SHA-256 checksums, deduplicated by `question_id`, and enriched with all answers, question comments, and answer comments. Pre-deduplication per-query statistics are archived in [`collection/stackoverflow_query_summary.csv`](collection/stackoverflow_query_summary.csv).

### Collection Commands and Output Locations

Run from inside `collection/`:

```bash
# Bounded connectivity check (up to 20 items per source/repository)
python collect.py github --max-items 20
python collect.py stackoverflow --max-items 20

# Collect a single GitHub repository
python collect.py github --repo vllm-project/vllm

# Full study-window collection across both platforms
python collect.py all
```

- **Raw compressed shards:** written to `collection/data/raw/github/<owner>__<repo>/` and `collection/data/raw/stackoverflow/snapshot-<date>/` (`.jsonl.gz`).
- **Collection audit manifests:** written to `collection/state/manifests/github_collection.json` and `collection/state/manifests/stackoverflow_collection.json`.
- Both `collection/data/` and `collection/state/` are excluded from Git via `collection/.gitignore`. See [`collection/README.md`](collection/README.md) for full CLI options.

---

## 4. Annotation & Analysis

### Two-Phase Corpus Overview
1. **Phase 1 — Deployment Issue Screening (`n = 54,757`)**
   - Stored in [`annotation/summary/phase1_annotation_summary.jsonl`](annotation/summary/phase1_annotation_summary.jsonl) (and [`annotation/prevalence/master_labels.jsonl`](annotation/prevalence/master_labels.jsonl)).
   - Classifies `50,283` GitHub issues and `4,474` Stack Overflow questions into `Deployment Bug` (`25,309`), `Non-deployment Bug` (`5,590`), `Non-bug` (`23,760`), and `Unclear` (`98`).
2. **Phase 2 — Multi-Dimensional Taxonomy Annotation (`n = 4,000`)**
   - Stored in [`annotation/summary/phase2_annotation_summary.jsonl`](annotation/summary/phase2_annotation_summary.jsonl).
   - Stratified sample of `4,000` deployment issues (`3,471` GitHub + `529` Stack Overflow) annotated across L1 deployment stages (`7` categories), L2 symptoms (`39` categories + `other_candidate`), primary root causes (`13` categories + `other_candidate` + `unknown`), repair strategies (`12` categories + `other_candidate` + `no_fix`), evidence strength, and resolution status, accompanied by inverse-probability sampling weights (`inclusion_probability`, `analysis_weight`).

### Mapping to Manuscript Research Questions, Figures, and Tables

| Study Component / RQ | Released Data Files (`annotation/`) | Figures (`picture/`) & Codebook Tables (`tables/`) |
|---|---|---|
| **Methodology & Lifecycle** | `summary/phase1_annotation_summary.jsonl`, `summary/phase2_annotation_summary.jsonl` | `picture/llm_development_deployment_lifecycle.pdf`, `picture/study_flow.pdf`, `tables/Evidence_and_Resolution_Dimensions.pdf` |
| **RQ1: Prevalence & Trends** | `prevalence/master_labels.jsonl`, `prevalence/quarterly_counts.csv`, `summary/phase1_annotation_summary.jsonl` | `picture/rq1_quarterly_prevalence_counts.pdf` (`.png`) |
| **RQ2: Stages, Symptoms & Deployment Forms** | `summary/phase2_annotation_summary.jsonl`, `deployment_form/form_review_case_level.csv`, `deployment_form/form_review_changes.csv`, `deployment_form/form_review_stratified_audit_sample.csv` | `picture/rq2_l1_classification_tree.pdf` (`.png`), `picture/form_stage_alluvial.pdf` (`.png`), `tables/Deployment_Stage_Definitions.pdf`, `tables/Symptom_Category_Definitions.pdf`, `tables/Full_Stage_Symptom_Taxonomy.pdf` |
| **RQ3: Root Causes & Stage Associations** | `root_cases/root_cause_coverage_all_4000.csv`, `root_cases/known_root_cause_cases.csv`, `root_cases/root_cause_details.csv`, `root_cases/stage_standardized_residuals.csv`, `root_cases/confirmed_supported_root_by_form_long.csv`, `root_cases/confirmed_supported_root_by_symptom_long.csv` | `picture/rq3_root_distribution.pdf` (`.png`), `picture/rq3_root_stage_residuals.pdf` (`.png`), `tables/Root_Cause_Categories.pdf` |
| **RQ4: Repair Strategies & Root-to-Fix Flows** | `fix_strategy/non_no_fix_cases.csv`, `fix_strategy/fix_strategy_details.csv`, `fix_strategy/fix_and_root_evidence_summary.csv`, `fix_strategy/non_no_fix_unknown_root_cases.csv`, `fix_strategy/root_fix_standardized_residuals.csv`, `fix_strategy/adopted_root_cause_to_fix_strategy_long.csv`, `fix_strategy/adopted_root_fix_standardized_residuals.csv`, `fix_strategy/representative_fix_strategy_evidence.csv`, `fix_strategy/representative_root_to_fix_evidence.csv` | `picture/rq4_fix_distribution.pdf` (`.png`), `picture/rq4_root_fix_sankey.pdf` (`.png`), `tables/Repair_Strategies.pdf` |

See [`annotation/README.md`](annotation/README.md) for detailed column descriptions of every dataset.

### Core Schema Reference

| Field | Meaning |
|---|---|
| `case_id` | Stable identifier: `github:<owner/repo>#<number>:0` or `stackoverflow:<question_id>:0`. |
| `source` | Source platform (`github` or `stackoverflow`). |
| `source_url` | Public URL to the original GitHub issue or Stack Overflow question. |
| `defect_type_l1` | Primary deployment lifecycle stage (7 categories). |
| `defect_type_l2` | Specific deployment symptom nested under `defect_type_l1`. |
| `root_cause_primary` | Primary underlying root-cause category (`unknown` when evidence is insufficient). |
| `root_cause_confidence` | Root-cause evidence tier: `Confirmed`, `Supported`, `Inferred`, or `Unknown`. |
| `fix_strategy_primary` | Primary repair strategy category (`no_fix` when no concrete repair is documented). |
| `fix_evidence` | Repair evidence tier: `Verified Fix`, `Confirmed Resolution`, `Adopted Workaround`, `Proposed Fix`, or `No Fix`. |
| `resolution_status` | Observed outcome at the study snapshot (`fixed`, `workaround`, `unresolved`, etc.). |
| `*_evidence_ids` | Anchors referencing specific discussion/comment items in the source thread. |
| `inclusion_probability` | Stratified sampling probability of entering the 4,000-case Phase 2 corpus. |
| `analysis_weight` | Inverse-probability weight (`1 / inclusion_probability`) used for population estimates. |

### Quick Start: Inspecting Released Data in Python

```python
import csv
import json
from pathlib import Path

# Load Phase 2 detailed annotations (n = 4,000)
phase2_path = Path("annotation/summary/phase2_annotation_summary.jsonl")
with phase2_path.open(encoding="utf-8") as handle:
    cases = [json.loads(line) for line in handle if line.strip()]

print(f"Phase 2 cases: {len(cases)}")
print("Sample stage:", cases[0]["defect_type_l1"])

# Load RQ1 quarterly prevalence counts
rq1_path = Path("annotation/prevalence/quarterly_counts.csv")
with rq1_path.open(encoding="utf-8", newline="") as handle:
    quarterly_rows = list(csv.DictReader(handle))

print("First quarterly record:", quarterly_rows[0])
```

---

## 5. Citation

Until a final bibliographic record and archival DOI are assigned, please cite the manuscript and accompanying replication package as:

```bibtex
@misc{li2026deploymentissues,
  title  = {An Empirical Study of Deployment Issues in LLM-Based Software},
  author = {Li, Miaoer and Huang, Zhiqiu and Yang, Wenhua and Xie, Jian and Li, Weiwei and Yu, Yaoshen},
  year   = {2026},
  note   = {Manuscript and accompanying replication package}
}
```
