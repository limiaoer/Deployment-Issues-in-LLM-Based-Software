# Provenance

This directory was assembled from the formal experiment at:

`D:\APP\codex\workspace\LLM-deployment-bug-empirical-study\llm_deployment_bug_study`

Source mapping:

- `src/collection_collectors/github.py` derives from `src/llm_deploy_study/collectors/github.py`.
- `src/collection_collectors/stackoverflow.py` derives from the formal terms-v2 implementation in `src/llm_deploy_study/collectors/stackoverflow_terms_v2.py` and its runner `scripts/build_so_terms_v2.py`.
- `config/repositories.yaml`, `config/stackoverflow_terms_v2.yaml`, and `config/stackoverflow_reviewed_tags.json` preserve the formal repository frame, terms-v2 entity frame, and independently reviewed include-tag set.
- Tests derive from `tests/unit/test_collectors.py` and `tests/unit/test_stackoverflow_terms_v2.py`.

Clean-package adaptations are limited to standalone CLI/config loading, parameterized snapshot dates, cap/snapshot/comment-aware immutable filenames, relative manifest paths, safer exception text, explicit client cleanup, and removal of annotation/analysis dependencies. No raw experiment data, response cache, logs, PID/state files, local `.env`, or credentials were copied.

