import math

from evaluation.stats import (
    mcnemar_exact,
    percentile_summary,
    scene_clustered_bootstrap_ci,
    task_stratified_paired_bootstrap_ci,
    wilson_ci,
)
from evaluation.vlm_scorer import VLMScorer


def test_mcnemar_exact_preserves_small_p_values():
    res = mcnemar_exact([True] * 60 + [False] * 120, [False] * 60 + [True] * 9 + [False] * 111)
    assert res["b_only_a"] == 60
    assert res["c_only_b"] == 9
    assert res["p_value"] > 0.0
    assert math.isclose(res["p_value"], 2.24445e-10, rel_tol=1e-3)


def test_task_stratified_paired_bootstrap_ci():
    per_task_a = {
        "T1": [True] * 25 + [False] * 5,
        "T2": [True] * 28 + [False] * 2,
    }
    per_task_b = {
        "T1": [True] * 10 + [False] * 20,
        "T2": [True] * 14 + [False] * 16,
    }
    res = task_stratified_paired_bootstrap_ci(per_task_a, per_task_b, n_boot=5000, seed=42)
    assert res["n_matched"] == 60
    assert res["n_strata"] == 2
    assert math.isclose(res["diff_pp"], 48.33, abs_tol=0.01)
    assert res["ci95_pp"][0] < res["diff_pp"] < res["ci95_pp"][1]


def test_scene_clustered_bootstrap_ci():
    clusters = [[10.0, 20.0], [30.0, 40.0], [15.0, 25.0], [5.0, 15.0], [20.0, 30.0]]
    rmse = scene_clustered_bootstrap_ci(clusters, metric="rmse", n_boot=2000, seed=42)
    rate20 = scene_clustered_bootstrap_ci(clusters, metric="rate_lt", threshold=20.0, n_boot=2000, seed=42)
    med = scene_clustered_bootstrap_ci(clusters, metric="median", n_boot=2000, seed=42)
    iqr = scene_clustered_bootstrap_ci(clusters, metric="iqr", n_boot=2000, seed=42)
    assert rmse["n_clusters"] == 5
    assert rmse["n_obs"] == 10
    assert rmse["ci95"][0] <= rmse["estimate"] <= rmse["ci95"][1]
    assert rate20["estimate"] == 40.0
    assert med["estimate"] == 20.0
    assert iqr["estimate"] > 0.0
    assert wilson_ci(15, 20)[0] < 75.0 < wilson_ci(15, 20)[1]
    assert percentile_summary([10.0, 20.0, 30.0], n_boot=100, seed=1)["p50"] == 20.0


def test_vlm_parse_negated_phrases_and_missing_visual_success():
    for phrase in ("not true", "No, it is not true", "false", "no", "False (not true)"):
        parsed = VLMScorer._parse(
            f"VISUAL_SUCCESS: {phrase}\nVISUAL_SCORE: 0.25\nFAILURE_CODE: F_XY_ALIGN\nISSUE: misaligned"
        )
        assert parsed["visual_success"] is False, f"Failed on {phrase}"
        assert parsed["parse_error"] is False

    for pos in ("True", "YES", "true."):
        parsed = VLMScorer._parse(
            f"VISUAL_SUCCESS: {pos}\nVISUAL_SCORE: 1.0\nFAILURE_CODE: None\nISSUE: None"
        )
        assert parsed["visual_success"] is True, f"Failed on {pos}"
        assert parsed["parse_error"] is False

    missing = VLMScorer._parse("VISUAL_SCORE: 0.90\nFAILURE_CODE: None\nREASONING: looks ok")
    assert missing["parse_error"] is True
    assert missing["visual_success"] is False

    invalid = VLMScorer._parse("VISUAL_SUCCESS: unclear\nVISUAL_SCORE: 0.50")
    assert invalid["parse_error"] is True
    assert invalid["visual_success"] is False


def test_vlm_evaluate_sets_evaluation_error_when_missing_visual_success():
    class MissingVerdictClient:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    class Msg:
                        content = "REASONING: Cubes look close.\nVISUAL_SCORE: 0.85\nFAILURE_CODE: None"
                    class Choice:
                        message = Msg()
                    class Resp:
                        choices = [Choice()]
                    return Resp()

    class DummyCamera:
        def capture_b64(self, view_name, save_dir=None):
            return {"b64": "AA==", "view": view_name}

    scorer = VLMScorer(DummyCamera(), client=MissingVerdictClient(), max_retries=1)
    res = scorer.evaluate("stack blue on red", allow_pointcloud_fallback=False)
    assert res["evaluation_error"] is True
    assert res["success"] is False
    assert res["score"] == 0.0


def test_vlm_evaluate_handles_negated_verdict_cleanly():
    class NegatedVerdictClient:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    class Msg:
                        content = (
                            "VISUAL_SUCCESS: not true\n"
                            "VISUAL_SCORE: 0.20\n"
                            "FAILURE_CODE: F_Z_DROP\n"
                            "ISSUE: Top block fell\n"
                            "LEARNED_INSTRUCTION: Lower release margin\n"
                            "REASONING: Top cube sits on table."
                        )
                    class Choice:
                        message = Msg()
                    class Resp:
                        choices = [Choice()]
                    return Resp()

    class DummyCamera:
        def capture_b64(self, view_name, save_dir=None):
            return {"b64": "AA==", "view": view_name}

    scorer = VLMScorer(DummyCamera(), client=NegatedVerdictClient(), max_retries=1)
    res = scorer.evaluate("stack blue on red", allow_pointcloud_fallback=False)
    assert res["evaluation_error"] is False
    assert res["success"] is False
    assert res["failure_code"] == "F_Z_DROP"
    assert res["diagnostic"] is not None


def test_vlm_pointcloud_fallback_missing_visual_success_errors():
    class MissingVerdictClient:
        class chat:
            class completions:
                @staticmethod
                def create(**kwargs):
                    class Msg:
                        content = "REASONING: Looks aligned.\nVISUAL_SCORE: 0.9\nFAILURE_CODE: None"
                    class Choice:
                        message = Msg()
                    class Resp:
                        choices = [Choice()]
                    return Resp()

    class DummyCamera:
        def capture_b64(self, view_name, save_dir=None):
            return {"b64": "AA==", "view": view_name}

    scorer = VLMScorer(DummyCamera(), client=MissingVerdictClient(), max_retries=1)
    res = scorer.evaluate(
        "stack blue on red",
        perceived_details={"red_cube": {"position": [0.1, 0.0, 0.445]}},
        prefer_multimodal=False,
        allow_pointcloud_fallback=True,
    )
    assert res["evaluation_error"] is True
    assert res["success"] is False
    assert res["score"] == 0.0


def test_ontology_bilingual_unstack_and_container_variants():
    from calibration.ontology import CanonicalTaskOntology

    ont = CanonicalTaskOntology(llm_client=None)
    s1 = ont.parse("put the blue cube on the red cube, but red is already on blue")
    s2 = ont.parse("although red is already on blue, put the blue cube on red")
    for sp in (s1, s2):
        assert sp.canonical_type == "UNSTACK_SWAP"
        assert sp.ordered_objects == ["red_cube", "blue_cube"]
        assert sp.initial_stacks == [["red_cube", "blue_cube"]]
        assert len(ont.decompose_checkpoints(sp)) == 2

    c1 = ont.parse("pack the red, blue, and green blocks into the brown box")
    assert c1.canonical_type == "PLACE_INSIDE"
    assert c1.target_container == "brown_box"

