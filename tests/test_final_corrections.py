import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANALYSIS = ROOT / "benchmark/results/consolidated/final_corrections_analysis.json"


def _load():
    return json.loads(ANALYSIS.read_text(encoding="utf-8"))


def test_e2_rule_planner_routing_audit():
    d = _load()["e2_rule_planner_routing_audit"]
    totals = d["totals"]
    assert totals["n"] == 126
    assert totals["raw_routed_eq_expected"] == 16
    assert totals["used_template"] == 77
    assert totals["not_used_template"] == 49
    assert totals["used_template"] + totals["not_used_template"] == 126
    assert totals["derived_eff_ok"] == 64
    assert d["by_family"]["K1_KNOWN_UNSEEN_PHRASINGS"]["raw_routed_eq_expected"] == 16
    assert d["by_family"]["A1_AMBIGUOUS_COMMANDS"]["derived_eff_ok"] == 8
    assert totals["derived_eff_ok"] - d["by_family"]["A1_AMBIGUOUS_COMMANDS"]["derived_eff_ok"] == 56


def test_gpt_subset_sensitivity_control_c_vs_01():
    g = _load()["gpt_task_subset_sensitivity"]
    assert g["S0_all_6"]["control_c_vs_01"]["diff_pp"] == 33.33
    assert g["S1_excl_T4"]["control_c_vs_01"]["diff_pp"] == 26.44
    assert g["S2_excl_T2"]["control_c_vs_01"]["diff_pp"] == 25.56
    assert g["S3_excl_T2_T4"]["control_c_vs_01"]["diff_pp"] == 15.0
    assert g["S3_excl_T2_T4"]["control_c_vs_01"]["p_holm"] < 1e-4


def test_qwen_subset_sensitivity_control_c_vs_01():
    q = _load()["qwen_task_subset_sensitivity"]
    assert q["S0_all_6"]["control_c_vs_01"]["diff_pp"] == 28.89
    assert q["S1_excl_T4"]["control_c_vs_01"]["diff_pp"] == 19.33
    assert q["S2_excl_T2"]["control_c_vs_01"]["diff_pp"] == 20.0
    assert q["S3_excl_T2_T4"]["control_c_vs_01"]["diff_pp"] == 5.83
    assert round(q["S3_excl_T2_T4"]["control_c_vs_01"]["p_holm"], 3) == 0.506


def test_e1_task_level_exact_signflip():
    sf = _load()["e1_task_level_exact_signflip_exploratory"]
    assert sf["control_c_vs_01"]["exact_total"] == 64
    assert sf["control_c_vs_01"]["p_exact_two_sided"] == 0.0625
    assert sf["hybrid_vs_01"]["p_exact_two_sided"] == 0.0625
    assert sf["11_vs_01"]["p_exact_two_sided"] == 0.0625
    assert sf["10_vs_00"]["p_exact_two_sided"] == 0.21875
