# RoboTeach — Controlled Component Analysis in LLM-Based Robotic Manipulation

Experimental platform, frozen simulation logs, statistical analysis scripts, and regression tests for the PyBullet robotic manipulation component analysis study.

## Release Scope

- **Latest scientific release tag:** `v1.1.1` (`8cc96b187d31d7bf023ed9873364fd7fc74f0347`)
- **Historical tags preserved:**
  - `v1.1.0` (`a6e40c2df7d25d555e452818b6fbeda49ec1729d`): main E1–E3, follow-up E7–E9, second-model (`qwen3.8-27b`), and sorted-pair replay release.
  - `v1.0.0` (`8d8b34703b2a9bc19517ee958b49229205b1a3ad`): initial frozen E1–E3 experiment release (protocol lock `7936157`).

No unpublished manuscript drafts or API keys are included in this repository.

## Raw Records Layout

- `benchmark/results/final_rev/`: primary isolated E1–E3 runs (`gpt-6-luna`), `T0` isolation and occlusion logs, and `global_api_budget.json`.
- `benchmark/results/e7e9/`: follow-up prompt controls (`E1-Neutral`, `E1-Clause`) and open-weight second-model check (`qwen3.8-27b`).
- `benchmark/results/consolidated/`: zero-API diagnostic audits and post-hoc sensitivity analyses (`reanalysis.json`, `final_corrections_analysis.json`).
- `benchmark/results/pair_order_replay/`: post-hoc sorted-contact-pair (`deterministicOverlappingPairs`) replay of recorded plans.

## Reproducing Frozen Analyses & Tests (Zero API Calls)

Tested reference environment: **Linux, Python 3.14.10, PyBullet 3.2.7, NumPy 2.4.4**.

```bash
# Recompute post-hoc S0–S3, S4 leave-one-task-out, 2^6 exact sign-flip, and E2 routing audit
python3 benchmark/final_corrections_analysis.py

# Run the repository test suite
python3 -m pytest -q
```

## Reproducibility Boundaries

- All experiments are **simulation-only (PyBullet)**; no physical robot hardware trials or independent non-author human commands are included.
- Differences in **Python version, PyBullet build, and platform/CPU floating-point behavior** can introduce small variations in deterministic physics outcomes; exact bit-level replay applies to the same runtime build environment.
- Sorted-pair replay re-executes **recorded plans** rather than issuing new LLM calls.
