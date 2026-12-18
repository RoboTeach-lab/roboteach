"""Logic of the post-hoc pair-order replay; no simulation and no API."""
import pytest

from benchmark import e7e9_protocol as P
from benchmark import pair_order_analysis as A
from benchmark import pair_order_replay as R


def msgs(text):
    return [{"role": "user", "content": text}]


def test_prompt_comparison_separates_numbers_from_words():
    assert R.compare_prompt(msgs("x=0.100"), msgs("x=0.100")) == {"identical": True, "max_number_diff": 0.0}
    assert R.compare_prompt(msgs("x=0.100"), msgs("x=0.102"))["max_number_diff"] == pytest.approx(0.002)
    assert R.compare_prompt(msgs("red 0.100"), msgs("blue 0.100"))["max_number_diff"] is None


def test_prompt_comparison_ignores_the_clause_e8_deleted():
    assert R.compare_prompt(msgs("a " + P.RESTRICTIVE_CLAUSE + "b"), msgs("a b"))["identical"]


def test_client_replays_in_order_and_stops_when_nothing_is_recorded():
    R.ReplayClient.queue = [{"messages": msgs("p"), "raw_response": "one"}, {"messages": msgs("p"), "raw_response": "", "no_response": "HTTP 500"}]
    R.ReplayClient.checks = []
    client = R.ReplayClient()
    assert client.chat.completions.create(messages=msgs("p")).choices[0].message.content == "one"
    with pytest.raises(RuntimeError, match="HTTP 500"):
        client.chat.completions.create(messages=msgs("p"))
    with pytest.raises(R.NoRecordedResponse):
        client.chat.completions.create(messages=msgs("p"))
    assert len(client.call_logs) == 2


def test_behaviour_key_merges_only_trials_that_run_the_same_code():
    rec = {"generated_codes": ["home()"], "used_template": False}
    base = R.behaviour_key("e1", ("T", 1), {"auto_safe_lift": True, "use_checkpoints": False}, rec)
    assert base == R.behaviour_key("e1", ("T", 1), {"auto_safe_lift": True, "use_checkpoints": False, "success_conditions": "other prompt"}, rec)
    assert base != R.behaviour_key("e1", ("T", 2), {"auto_safe_lift": True, "use_checkpoints": False}, rec)
    assert base != R.behaviour_key("e1", ("T", 1), {"auto_safe_lift": False, "use_checkpoints": False}, rec)
    assert base != R.behaviour_key("e1", ("T", 1), {"auto_safe_lift": True, "use_checkpoints": True}, rec)
    assert base != R.behaviour_key("e1", ("T", 1), {"auto_safe_lift": True, "use_checkpoints": False}, {**rec, "generated_codes": ["home()", "home()"]})


def test_t1_outcomes_name_the_broken_rule():
    from benchmark.t1_failure_diagnosis import STACK

    def rec(dz=0.045, dx=0.0):
        return {"strict_success": False, "final_poses": {c: [i * dx, 0, 0.02 + i * dz, 0, 0, 0, 1] for i, c in enumerate(STACK)}}

    assert A.t1_outcome({"strict_success": True, "final_poses": {}}) == "success"
    assert A.t1_outcome(rec(dz=0.0)) == "not_stacked"
    assert A.t1_outcome(rec(dx=0.05)) == "offset"
    assert A.t1_outcome(rec()) == "stacked_but_plan_failed"


def arm(values):
    return {"rep1": {"T": {"records": [{"seed": i, "strict_success": v} if v is not None else {"seed": i, "needs_new_llm_call": True} for i, v in enumerate(values)]}}}


def test_unreplayed_trials_are_never_counted_as_outcomes_without_saying_so():
    a, b = arm([True, None, True]), arm([False, False, False])
    assert A.unreplayed({"a": a, "b": b}) == {"T": {1}}
    out = A.bounds({"a": a, "b": b}, [("a", "b")])["a_vs_b"]
    assert (out["against"]["a"], out["in_favour"]["a"]) == ("2/3", "3/3")


def test_seed_comes_from_the_archive_when_a_trial_was_not_replayed():
    old, new = arm([True, False]), {"rep1": {"T": {"records": [{"strict_success": True}, {"needs_new_llm_call": True}]}}}
    assert [r["seed"] for r in A.with_seeds(old, new)["rep1"]["T"]["records"]] == [0, 1]


def test_scenes_are_dropped_only_when_a_prompt_moves_by_more_than_the_last_digit():
    def one(diff):
        return {"rep1": {"T": {"records": [{"seed": 7, "prompts": [{"identical": diff == 0, "max_number_diff": diff}]}]}}}

    assert A.scenes_with_changed_prompt({"a": one(0.0), "b": one(0.001)}) == {}
    assert A.scenes_with_changed_prompt({"a": one(0.0), "b": one(0.002)}) == {"T": {7}}
    assert A.scenes_with_changed_prompt({"a": one(None)}) == {"T": {7}}


def test_camera_block_reproduces_the_published_contrasts_from_the_archive():
    pairs = A.e3_block(A.e3_archive())["contrasts"]
    assert (pairs["4cam_vs_1cam_top3d_nocache"]["b"], pairs["4cam_vs_1cam_top3d_nocache"]["c"]) == (33, 1)
    assert pairs["4cam_vs_1cam_top3d_withcache"]["mcnemar_p"] == pytest.approx(1.943e-5, rel=1e-3)
