"""Checks for the exact sign-flip enumeration and the frozen factorial counts (zero API)."""
import itertools
import json
import os

import pytest

from benchmark import consolidated_reanalysis as C


def _brute(d):
    obs = abs(sum(d))
    hits = [abs(sum(s * x for s, x in zip(signs, d))) >= obs for signs in itertools.product((1, -1), repeat=len(d))]
    return sum(hits) / len(hits)


@pytest.mark.parametrize("d", [[1, 1, 1], [3, -1, 2, 0, 1], [1, -1], [0, 0], [2, 2, -3, 1, 1, 1, -1], [4] * 10])
def test_exact_signflip_matches_brute_force(d):
    assert C.exact_signflip_p(d) == pytest.approx(_brute(d), abs=1e-12)


def test_signflip_equals_mcnemar_for_binary_differences():
    a, b = [True] * 9 + [False] * 4, [False] * 9 + [True] * 4
    assert C.exact_signflip_p([int(x) - int(y) for x, y in zip(a, b)]) == pytest.approx(C.mcnemar_exact(a, b)["p_value"])


def test_monte_carlo_agrees_with_exact():
    d = [1, 1, 2, -1, 1, 3, -2, 1]
    mc = C.mc_signflip(d, draws=200_000)
    assert abs(mc["p"] - C.exact_signflip_p(d)) < 5 * mc["mc_se"]


def test_holm_step_down_is_monotone():
    h = C.holm_exact({"a": 0.01, "b": 0.02, "c": 0.5})
    assert h == {"a": 0.03, "b": 0.04, "c": 0.5}


def test_unequal_repetitions_are_rejected():
    with pytest.raises(ValueError):
        C.contrast({("t", 1): [1, 1]}, {("t", 1): [1]})


def test_factorial_cells_match_raw_logs():
    e1 = C.load("e1_main_isolated.json")["results"]
    totals = [sum(map(sum, C.extract_scene_matrix(e1[a]).values())) for a in C.FACTORIAL_ARMS]
    assert totals == [246, 255, 394, 427]


@pytest.mark.skipif(not os.path.exists(C.OUT_PATH), reason="run benchmark/consolidated_reanalysis.py first")
def test_saved_output_is_labelled_post_hoc():
    with open(C.OUT_PATH, encoding="utf-8") as fh:
        assert "POST-HOC" in json.load(fh)["label"]


def test_overlapping_spawns_do_not_change_any_holm_decision():
    with open(os.path.join(C.OUT_DIR, "reanalysis.json"), encoding="utf-8") as fh:
        out = json.load(fh)
    full, kept = out["family1"], out["overlapping_spawns_excluded"]
    assert len(kept["excluded_scenes"]) == 10
    assert {v["n_scenes"] for v in kept["family1"].values()} == {170}
    assert all((full[k]["p_holm"] < 0.05) == (v["p_holm"] < 0.05) and abs(full[k]["diff_pp"] - v["diff_pp"]) < 0.4
               for k, v in kept["family1"].items())
