# Released Annotations and Empirical Analysis Tables

This directory contains the released Phase 1 screening annotations (`n = 54,757`), Phase 2 multi-dimensional taxonomy annotations (`n = 4,000`), and the aggregated contingency/evidence tables backing Research Questions RQ1–RQ4 in **“An Empirical Study of Deployment Issues in LLM-Based Software.”**

---

## Directory Overview

### 1. `summary/` — Canonical Corpus Exports
- **`phase1_annotation_summary.jsonl`** (`54,757` records: `50,283` GitHub issues + `4,474` Stack Overflow questions):
  - Full Phase 1 screening results across the study frame (`2024-01-01` to `2026-06-30`).
  - Fields: `case_id`, `label` (`Deployment Bug`, `Non-deployment Bug`, `Non-bug`, `Unclear`), `confidence`, `reason_code`, `source`, `repository`, `created_at`, `closed_at`, `source_state`, `retrieval_band`, `first_pass_label`, `second_pass_label`, `second_pass_used`.
- **`phase2_annotation_summary.jsonl`** (`4,000` records: `3,471` GitHub + `529` Stack Overflow):
  - Stratified sample of confirmed deployment issues annotated under the frozen Phase 2 taxonomy (`7` L1 stages, `39` L2 symptoms + `other_candidate`, `13` root causes + `other_candidate` + `unknown`, `12` repair strategies + `other_candidate` + `no_fix`).
  - Fields: `case_id`, `defect_type_l1`, `defect_type_l2`, `root_cause_primary`, `root_cause_detail`, `root_cause_confidence`, `root_cause_evidence_ids`, `fix_strategy_primary`, `fix_strategy_detail`, `fix_evidence`, `fix_evidence_ids`, `resolution_status`, `original_l1`, `semantic_normalizations`, `taxonomy_normalization`.

### 2. `prevalence/` — RQ1 Prevalence & Temporal Trends
- **`master_labels.jsonl`** (`54,757` records): Master Phase 1 label export corresponding to `summary/phase1_annotation_summary.jsonl`.
- **`quarterly_counts.csv`** (`20` rows = `2` platforms × `10` quarters from `2024-Q1` to `2026-Q2`):
  - Columns: `platform`, `quarter`, `deployment_issue_count`, `non_deployment_issue_count`, `eligible_issue_count` (`Deployment Bug + Non-deployment Bug`), and `deployment_share` (`deployment_issue_count / eligible_issue_count`).
  - Directly backs **`picture/rq1_quarterly_prevalence_counts.pdf`**.

### 3. `deployment_form/` — RQ2 Deployment Forms & Stage Couplings
- **`form_review_case_level.csv`** (`4,000` rows):
  - Case-level deployment-form classification (`reviewed_deployment_form`), human-readable English display labels, `sankey_included` indicator (`2,968` supported-form cases vs. `1,032` cases without observable form evidence), `review_confidence`, `review_rule`, `review_evidence_basis`, `exclusion_reason`, L1 stage, L2 symptom, and inverse-probability sampling weights (`inclusion_probability`, `analysis_weight`).
  - Directly backs **`picture/form_stage_alluvial.pdf`**.
- **`form_review_changes.csv`** (`2,993` rows): Audit log of cases whose deployment-form assignments were refined from `original_deployment_form_v1` to `reviewed_deployment_form` (e.g., separating `self_hosted_service_topology_unspecified` from explicit `single_node_self_hosted_service`).
- **`form_review_stratified_audit_sample.csv`** (`100` rows): Stratified verification sample (`10` cases across each of the 7 deployment forms + `30` excluded cases across the 3 exclusion categories).

### 4. `root_cases/` — RQ3 Root Causes & Stage Associations
- **`root_cause_coverage_all_4000.csv`** (`41` rows): Unweighted and weighted counts and percentages for every `(root_cause_primary, root_cause_confidence)` pair across all `4,000` Phase 2 cases (`473` Confirmed, `172` Supported, `606` Inferred, `2,749` Unknown). Directly backs **`picture/rq3_root_distribution.pdf`**.
- **`known_root_cause_cases.csv`** (`1,251` rows): Full metadata and sampling weights for all Phase 2 cases with a known (`Confirmed`, `Supported`, or `Inferred`) primary root cause (`4,000 - 2,749 = 1,251`).
- **`root_cause_details.csv`** (`1,251` rows): Concise case-level root-cause descriptions, confidence tiers, evidence anchor IDs, and source URLs.
- **`stage_standardized_residuals.csv`** (`77` rows): Contingency counts, expected frequencies, standardized Pearson residuals, raw *p*-values, and Benjamini–Hochberg adjusted *q*-values (`significant_bh_0_05`) between `root_cause_primary` and `deployment_stage_primary`. Directly backs **`picture/rq3_root_stage_residuals.pdf`**.
- **`confirmed_supported_root_by_form_long.csv`** (`91` rows): Cross-tabulation of high-confidence (`Confirmed` + `Supported`, `n = 645`) root causes across reviewed deployment forms.
- **`confirmed_supported_root_by_symptom_long.csv`** (`429` rows): Cross-tabulation of high-confidence root causes across L2 symptom categories.

### 5. `fix_strategy/` — RQ4 Repair Strategies & Root-to-Fix Alignment
- **`non_no_fix_cases.csv`** (`756` rows): All Phase 2 cases with a documented repair strategy (`4,000 - 3,244 No Fix = 756`), including `Verified Fix` (`28`), `Confirmed Resolution` (`250`), `Adopted Workaround` (`245`), and `Proposed Fix` (`233`). Directly backs **`picture/rq4_fix_distribution.pdf`**.
- **`fix_strategy_details.csv`** (`756` rows): Concise repair descriptions, repair evidence tiers, resolution statuses, and source URLs.
- **`fix_and_root_evidence_summary.csv`** (`756` rows): Audit summary of linked root-cause and repair evidence item counts and character lengths.
- **`non_no_fix_unknown_root_cases.csv`** (`107` rows): Subset of repair-documented cases where a concrete repair or workaround was observed while the underlying root cause remained `unknown`.
- **`root_fix_standardized_residuals.csv`** (`56` rows): Standardized residuals and BH-adjusted *q*-values across root-cause and repair-strategy pairs (all documented repairs).
- **`adopted_root_cause_to_fix_strategy_long.csv`** (`169` rows): Unweighted and weighted flow counts from known root causes to adopted/verified repair strategies. Directly backs **`picture/rq4_root_fix_sankey.pdf`**.
- **`adopted_root_fix_standardized_residuals.csv`** (`49` rows): Standardized residuals and BH-adjusted *q*-values restricted to adopted/verified repairs.
- **`representative_fix_strategy_evidence.csv`** (`13` rows) & **`representative_root_to_fix_evidence.csv`** (`13` rows): Representative case excerpts (up to 500 characters) illustrating each repair strategy and dominant root-cause-to-fix pairing.
