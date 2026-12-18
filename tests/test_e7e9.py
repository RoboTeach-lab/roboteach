"""E7-E9 safeguards and analysis on archived or synthetic records. No API call is possible here."""
import json
import re
from types import SimpleNamespace

import httpx
import pytest

from benchmark import consolidated_reanalysis as C
from benchmark import e7e9_analysis as A
from benchmark import e7e9_protocol as P
from benchmark import e7e9_runner as E
from benchmark import budget_guard as BG
from planner.openai_client import OpenAIChatClient


@pytest.fixture(scope="module")
def archive():
    return C.load("e1_main_isolated.json")["results"]


def _sent_prompt(monkeypatch, tmp_path, prompt):
    sent = {}

    def fake(self, **kw):
        sent.update(kw)
        return SimpleNamespace(model="gpt-6-luna", retries=0, choices=[SimpleNamespace(message=SimpleNamespace(content="home()"))],
                               usage=SimpleNamespace(prompt_tokens=1, completion_tokens=1, cached_tokens=0, reasoning_tokens=0))

    monkeypatch.setattr(OpenAIChatClient, "_create_chat_completion", fake)
    client = E.ClauseDeletedClient(max_cost_usd=1.0, ledger_path=str(tmp_path / "l.json"), api_key="x")
    client._create_chat_completion(model="gpt-6-luna", messages=[{"role": "system", "content": "s"}, {"role": "user", "content": prompt}])
    return sent["messages"][1]["content"]


def test_e8_deletes_only_the_clause_from_the_archived_prompt(monkeypatch, tmp_path, archive):
    rec = archive["roboteach_default_no_lift_10"]["rep1"][C.T6]["records"][0]
    original = rec["llm_call_logs"][0]["messages"][1]["content"]
    edited = _sent_prompt(monkeypatch, tmp_path, original)
    before, after = original.split(P.RESTRICTIVE_CLAUSE)
    assert edited == before + after
    assert "wall" not in edited.lower().replace("obstacle_wall", "")


def test_e8_refuses_a_prompt_without_the_clause(monkeypatch, tmp_path):
    with pytest.raises(RuntimeError, match="exactly once"):
        _sent_prompt(monkeypatch, tmp_path, "no such clause")


def test_e9_never_uses_the_openai_key(monkeypatch, tmp_path):
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-leak")
    monkeypatch.delenv(P.E9_MODEL["api_key_env"], raising=False)
    with pytest.raises(RuntimeError, match="is not set"):
        E.OpenWeightClient(max_cost_usd=1.0, ledger_path=str(tmp_path / "l.json"))


def test_e9_payload_is_pinned(monkeypatch, tmp_path):
    monkeypatch.setenv(P.E9_MODEL["api_key_env"], "k")
    client = E.OpenWeightClient(max_cost_usd=1.0, ledger_path=str(tmp_path / "l.json"))
    body = client._build_payload(model=P.E9_MODEL["id"], messages=[], max_tokens=450)
    assert body["provider"]["allow_fallbacks"] is False and body["provider"]["quantizations"] == ["bf16"]
    assert (body["temperature"], body["reasoning_effort"], body["max_tokens"]) == (0.0, "none", 450)


def test_neutral_fewshot_leaks_no_task_geometry():
    text = P.NEUTRAL_FEWSHOT
    assert not re.search(r"0\.062|0\.075|0\.032|0\.290|0\.455|0\.475|box|container|wall|stack|row|diagonal|_cube", text)
    targets = re.findall(r"move_to\((\[.*?\])\)\nrelease", text)
    assert len(targets) == len(set(targets)) == 5


def test_default_invocation_is_a_dry_run(monkeypatch, capsys):
    monkeypatch.setattr("sys.argv", ["x", "--exp", "e9_e1"])
    monkeypatch.setattr(E, "run", lambda *_: pytest.fail("paid path reached"))
    E.main()
    assert json.loads(capsys.readouterr().out)["dry_run"] is True


def test_trial_counts_match_the_requested_scope():
    est = P.cost_estimate()
    assert est["E7 neutral few-shot"]["trials"] == 540 and est["E8 lift OFF"]["trials"] == 90
    assert 180 * len(P.E9_E1_ARMS) + 126 * len(P.E9_E2_ARMS) == est["E9 Qwen3.8-27B"]["trials"] == 1278
    assert est["E7 neutral few-shot"]["usd"] < P.CAPS["e7"] and est["E9 Qwen3.8-27B"]["usd"] < P.CAPS["e9"]


def test_analysis_recovers_known_differences(archive):
    same = A.analyze_e7(archive["four_cameras_lift_01"], archive)
    assert same["family"]["neutral_vs_lift_01"]["diff_pp"] == 0.0 and same["family"]["neutral_vs_lift_01"]["p_holm"] == 1.0
    assert same["family"]["handbook_vs_neutral"]["diff_pp"] == pytest.approx(33.33, abs=0.01)
    alt = C.load("e1_obstacle_decouple.json")["results"]["obstacle_unrestricted_no_lift"]
    original = archive["roboteach_default_no_lift_10"]
    split = A.analyze_e8(original, original, alt)["family"]
    assert split["removal_only"]["diff_pp"] == 0.0 and split["advice_given_removal"]["diff_pp"] == pytest.approx(38.89, abs=0.01)


def test_e9_analysis_runs_on_single_repetition_records(archive):
    e1 = {a: {"rep1": archive[a]["rep2"]} for a in P.E9_E1_ARMS}
    out = A.analyze_e9(e1, C.load("e2_unseen_leakfree.json")["results"], archive)
    assert all(v == {"trials": 180, "prompt_as_expected": 180, "start_poses_equal_archive": 180} for v in out["e1_parity"].values())
    assert out["routing"]["E1 known tasks"]["routed_correctly"] == 180
    assert len(out["e1_family"]) == 4 and len(out["e2_family_command_clustered"]) == 3
    assert out["e2_family_command_clustered"]["control_c_handbook_vs_hybrid_json"]["p_holm_command"] == pytest.approx(0.119, abs=0.001)
    assert out["hybrid_relative_token_saving_pct"]["control_c_handbook"] > 60


def test_neutral_prompt_parity_rule_matches_the_planner(archive):
    """The expected-prompt rule, applied to the handbook text, reproduces the archived handbook prompts."""
    expected = lambda t: A.add_neutral_examples(t).replace(P.NEUTRAL_FEWSHOT, P.CONTROL_C_HANDBOOK.strip())  # noqa: E731
    parity = A.prompt_parity({"rep1": archive["control_c_handbook"]["rep1"]}, archive["four_cameras_lift_01"], expected)
    assert parity["prompt_as_expected"] == parity["trials"] == 180


def test_valid_scene_set_is_the_outcome_blind_audit(archive):
    bad = C.invalid_scenes("E1")
    assert sum(map(len, bad.values())) == 10 and sum(map(len, C.invalid_scenes("E2").values())) == 4
    out = A.analyze_e7(archive["four_cameras_lift_01"], archive)
    assert out["family_valid_scenes"]["handbook_vs_neutral"]["n_scenes"] == 170
    assert out["family_valid_scenes"]["handbook_vs_neutral"]["equal_task_weight"]["scenes_per_task"]["T4_PLACE_INSIDE"] == 25


def _client_with(monkeypatch, tmp_path, body, status=200):
    monkeypatch.setenv(P.E9_MODEL["api_key_env"], "k")
    monkeypatch.setattr("time.sleep", lambda *_: None)
    client = E.OpenWeightClient(max_cost_usd=1.0, ledger_path=str(tmp_path / "l.json"))
    hooks = client._http.event_hooks
    client._http = httpx.Client(base_url="https://x", event_hooks=hooks, transport=httpx.MockTransport(lambda req: httpx.Response(status, json=body)))
    return client


BODY = {"id": "r1", "model": "qwen/qwen3.8-27b-20260814", "provider": "Crusoe", "choices": [{"message": {"content": "home()"}, "finish_reason": "stop"}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 10, "cost": 0.00027}}


def test_provider_and_billed_cost_are_recorded(monkeypatch, tmp_path):
    client = _client_with(monkeypatch, tmp_path, BODY)
    client.chat.completions.create(model=P.E9_MODEL["id"], messages=[])
    log = client.call_logs[0]
    assert (log["provider"], log["billed_usd"], log["finish_reason"], log["reasoning_effort"]) == ("Crusoe", 0.00027, "stop", "none")
    assert not E.is_missing({"llm_call_logs": client.call_logs})


def test_provider_fallback_aborts_the_run(monkeypatch, tmp_path):
    client = _client_with(monkeypatch, tmp_path, {**BODY, "provider": "Other"})
    with pytest.raises(BG.UnexpectedModelError):
        client.chat.completions.create(model=P.E9_MODEL["id"], messages=[])


@pytest.mark.parametrize("body,status", [({"error": {"message": "overloaded"}}, 200), ({"error": "busy"}, 503)])
def test_call_without_response_marks_the_trial_missing(monkeypatch, tmp_path, body, status):
    client = _client_with(monkeypatch, tmp_path, body, status)
    with pytest.raises(RuntimeError):
        client.chat.completions.create(model=P.E9_MODEL["id"], messages=[])
    assert E.is_missing({"llm_call_logs": client.call_logs})


def test_missing_trials_are_rerun_once(tmp_path):
    lost = {"seed": 1, "strict_success": False, "llm_call_logs": [{"no_response": "x"}]}
    kept = {"seed": 2, "strict_success": True, "llm_call_logs": [{}]}
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"results": {"arm": {"rep1": {"T1": {"strict_success": 1, "records": [lost, kept]}}}}}))
    calls = []
    worker = lambda cfg: calls.append(cfg) or [{"seed": 1, "strict_success": True, "llm_call_logs": [{}]}]  # noqa: E731
    assert E.rerun_missing(str(path), lambda arm, t, rec: (arm, t, rec["seed"]), worker) == 1
    assert E.rerun_missing(str(path), lambda *a: a, worker) == 0 and calls == [("arm", "T1", 1)]
    cell = json.loads(path.read_text())["results"]["arm"]["rep1"]["T1"]
    assert cell["strict_success"] == 2 and cell["records"][1] == kept


def test_caps_add_up_to_the_approved_total():
    assert sum(P.CAPS.values()) == pytest.approx(3.60)


def test_budget_module_prices_are_untouched_by_import():
    assert (BG.STD_IN_PER_M, BG.STD_OUT_PER_M) == (0.10, 0.50)
