"""Round-2 P1 revision experiments (M2, M4/D.6, D.7, F).

Resumable per cell under benchmark/results/revision/.
Subcommands:
  --exp parser_unseen   : 140 unseen bilingual commands (rule parser vs LLM JSON schema parser)
  --exp json_hybrid     : 180 known scenes (llm_json_roboteach & hybrid_json_router)
  --exp gen_v2          : 5 OOD/compound tasks x 5 phrasings x 6 scenes = 150 scenes (4 arms)
  --exp k12_cl_open     : k=1.2 LLM (180x2) + closed-loop VLM baseline (180) + Groq open-weight gpt-oss-120b (30x2)
"""
import argparse
import collections
import json
import math
import multiprocessing
import os
import re
import sys
import time
from concurrent.futures import ProcessPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, ".env"), override=True)

import numpy as np  # noqa: E402
from groq import Groq  # noqa: E402

from benchmark.ablation_suite import BENCHMARK_TASKS, collect_scene  # noqa: E402
from benchmark import revision_experiments as R  # noqa: E402
from benchmark.generalization_experiment import evaluate_new  # noqa: E402
from calibration.memory import DEFAULT_KINEMATIC_PRIORS  # noqa: E402
from calibration.ontology import CanonicalTaskOntology, TaskSpec  # noqa: E402
from evaluation.oracle import GroundTruthOracle  # noqa: E402
from evaluation.stats import wilson_ci  # noqa: E402
from evaluation.vlm_scorer import VLMScorer  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from planner.cap import CaP  # noqa: E402
from planner.openai_client import OpenAIChatClient  # noqa: E402
from planner.progprompt import ProgPrompt  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from simulation.env import RoboTeachEnv  # noqa: E402
from skills.primitives import RobotSkills  # noqa: E402


# ---------------------------------------------------------------------------
# LLM JSON structured parser (with explicit UNKNOWN class for OOD routing)
# ---------------------------------------------------------------------------
JSON_PARSER_SYS = (
    "You parse Turkish or English tabletop robot manipulation commands into strict JSON. "
    "Available objects: red_cube, blue_cube, green_cube, yellow_cube, brown_box. "
    "Known canonical families (use ONLY if the ENTIRE command matches one of these 6 single-goal tasks):\n"
    "- STACK_ORDERED: build ONE single vertical tower of 2-4 cubes (ordered_objects bottom-to-top).\n"
    "- ALIGN_ROW: place 4 cubes in one collinear straight line/row on the table (ordered_objects in order).\n"
    "- DIAGONAL_PAIR: place cube(s) diagonally offset from reference cube(s) (relational_pairs=[[moving,ref],...]).\n"
    "- PLACE_INSIDE: put cube(s) inside brown_box (ordered_objects, target_container='brown_box').\n"
    "- UNSTACK_SWAP: command explicitly says one cube is ALREADY on another and asks to swap/re-stack them "
    "(initial_stacks=[[top_init, bottom_init]], ordered_objects=[bottom_goal, top_goal]).\n"
    "- OBSTACLE_CLEARANCE: carry cube over an obstacle wall/barrier to stack on another cube "
    "(ordered_objects=[bottom_goal, top_goal], has_obstacle=true).\n"
    "- UNKNOWN: ANY other task (e.g., midpoint/between, specific distance like 15 cm, TWO separate towers, "
    "compound multi-goal tasks combining box+stack, triangle/circle shapes, etc.).\n"
    "Output ONLY valid JSON with keys: canonical_type, ordered_objects, relational_pairs, "
    "target_container, initial_stacks, has_obstacle."
)


def llm_json_parse(client: OpenAIChatClient, command: str, model: str = "gpt-6-luna") -> TaskSpec:
    resp = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": JSON_PARSER_SYS},
            {"role": "user", "content": f'Command: "{command}"'},
        ],
        max_completion_tokens=450,
        reasoning_effort="low",
    )
    txt = (resp.choices[0].message.content or "").strip()
    m = re.search(r"\{.*\}", txt, re.DOTALL)
    if not m:
        return TaskSpec(raw_task=command, canonical_type="UNKNOWN", matched=False)
    try:
        data = json.loads(m.group(0))
    except Exception:
        return TaskSpec(raw_task=command, canonical_type="UNKNOWN", matched=False)

    fam = str(data.get("canonical_type", "UNKNOWN")).strip().upper()
    valid_fams = set(CanonicalTaskOntology.CANONICAL_FAMILIES)
    matched = fam in valid_fams
    pairs = [tuple(p) for p in (data.get("relational_pairs") or []) if isinstance(p, (list, tuple)) and len(p) == 2]
    istacks = [list(s) for s in (data.get("initial_stacks") or []) if isinstance(s, (list, tuple)) and len(s) == 2]
    return TaskSpec(
        raw_task=command,
        canonical_type=fam if matched else "UNKNOWN",
        ordered_objects=list(data.get("ordered_objects") or []),
        relational_pairs=pairs,
        target_container=data.get("target_container") or ("brown_box" if fam == "PLACE_INSIDE" else None),
        initial_stacks=istacks,
        has_obstacle=bool(data.get("has_obstacle", fam == "OBSTACLE_CLEARANCE")),
        matched=matched,
    )


# ---------------------------------------------------------------------------
# 1. Unseen colloquial bilingual parser benchmark (120 known + 20 OOD = 140)
# ---------------------------------------------------------------------------
UNSEEN_COMMANDS = {
    "STACK_ORDERED": {
        "tr": [
            "en dibe mavi, sonra kırmızı, ardından yeşil ve tepeye sarı gelecek biçimde blokları dik",
            "mavi zeminde kalsın; kırmızı, yeşil ve sarıyı sırayla onun tepesine çıkar",
            "dört küpü yukarı doğru mavi-kırmızı-yeşil-sarı dizilimiyle tek sütun haline getir",
            "mavi küpü taban yapıp üstüne sırayla kırmızı, yeşil, sarı ekle",
            "alttan başlayıp mavi, kırmızı, yeşil, sarı şeklinde dikey bir dizilim oluştur",
            "mavi altta dursun, üstüne kırmızı, onun üzerine yeşil, en üste de sarı koy",
            "sarı en tepede olacak biçimde alttan üste mavi, kırmızı, yeşil, sarı küpleri bindir",
            "mavi, kırmızı, yeşil ve sarı blokları tek bir dikey kule olacak şekilde oturt",
            "en aşağıda mavi küp, yukarısına sırasıyla kırmızı, yeşil ve sarı küpleri bırak",
            "mavi küpün üstüne kırmızıyı, kırmızının üstüne yeşili, yeşilin üstüne sarıyı çık",
        ],
        "en": [
            "start with blue on the desk and stack red, green, then yellow straight up",
            "build a four-high stack going upward: blue, red, green, yellow",
            "put red onto blue, green onto red, and yellow onto green to form a single stack",
            "raise a vertical column of cubes from bottom to top: blue, red, green, yellow",
            "leave blue at the base and pile red, green, yellow vertically above it",
            "assemble one tall tower ordered blue, red, green, yellow from table upward",
            "stack the four blocks into one column: blue lowest, then red, green, yellow highest",
            "construct a vertical four-cube stack with blue first, followed by red, green, yellow",
            "place blue on the bottom, red second, green third, and yellow at the peak",
            "pile blue, red, green, and yellow one atop the other into a single vertical stack",
        ],
    },
    "ALIGN_ROW": {
        "tr": [
            "kırmızı, mavi, yeşil, sarı küpleri masa üzerinde düz bir hat boyunca diz",
            "dört küpü kırmızıdan sarıya (kırmızı, mavi, yeşil, sarı) yan yana sıraya sok",
            "kırmızı, mavi, yeşil ve sarı blokları aynı çizgi üzerinde ardışık yerleştir",
            "masada kırmızı, mavi, yeşil ve sarı küplerden düzgün bir yatay sıra yap",
            "kırmızı, mavi, yeşil, sarı sırasıyla tüm blokları tek bir doğru üstüne getir",
            "dört bloğu üst üste koymadan kırmızı, mavi, yeşil, sarı düzeninde yan yana sırala",
            "kırmızı, mavi, yeşil ve sarı küpleri tek hizada aralarında boşlukla diz",
            "kırmızı, mavi, yeşil ve sarı blokları birbirinin yanına tek çizgi halinde koy",
            "masa üstünde kırmızı, mavi, yeşil ve sarı küpleri doğrusal olarak hizala",
            "kırmızı, mavi, yeşil, sarı küpleri paralel tek bir sıra oluşturacak şekilde yerleştir",
        ],
        "en": [
            "arrange the red, blue, green, and yellow blocks in one straight line across the table",
            "set red, blue, green, yellow beside each other along a single flat line",
            "form a horizontal queue of four cubes: red, blue, green, then yellow",
            "space red, blue, green, and yellow evenly side by side in a row",
            "put all four cubes on the table in one neat row ordered red, blue, green, yellow",
            "line red, blue, green, and yellow up along one axis without stacking",
            "deploy red, blue, green, yellow sequentially next to each other in a single line",
            "align the four cubes side-by-side on the table: red, blue, green, yellow",
            "place red, blue, green, and yellow cubes in a straight collinear order",
            "lay red, blue, green, yellow out in a neat single-file row on the tabletop",
        ],
    },
    "DIAGONAL_PAIR": {
        "tr": [
            "mavi bloğu kırmızının çaprazına al, yeşil bloğu da sarının çaprazına bırak",
            "kırmızı küpün köşegen hizasına maviyi, sarı küpün köşegen hizasına yeşili yerleştir",
            "maviyi kırmızıdan çapraz konuma, yeşili sarıdan çapraz konuma taşı",
            "kırmızıya çapraz olarak maviyi ve sarıya çapraz olarak yeşili koy",
            "mavi küp kırmızıya çapraz dursun, yeşil küp de sarıya çapraz dursun",
            "kırmızının çapraz köşesine mavi küpü, sarının çapraz köşesine yeşil küpü al",
            "maviyi kırmızının köşegen tarafına yerleştir ve yeşili sarının köşegen tarafına koy",
            "kırmızı bloğa göre çaprazda mavi, sarı bloğa göre çaprazda yeşil küp olsun",
            "mavi küpü kırmızının çaprazına kaydır, yeşil küpü sarının çaprazına kaydır",
            "kırmızının çaprazına mavi, sarının çaprazına yeşil blok gelecek biçimde taşı",
        ],
        "en": [
            "shift the blue block to a diagonal spot from red and green to a diagonal spot from yellow",
            "place blue diagonally off red, and place green diagonally off yellow",
            "move the blue cube diagonally relative to red; move green diagonally relative to yellow",
            "reposition blue diagonally away from red and green diagonally away from yellow",
            "set blue at a diagonal corner from red and green at a diagonal corner from yellow",
            "put the blue cube crosswise from red and the green cube crosswise from yellow",
            "offset the blue block diagonally from red, and do the same for green from yellow",
            "station blue diagonally next to red and green diagonally next to yellow",
            "place blue on a diagonal offset to red and green on a diagonal offset to yellow",
            "move blue diagonally from the red cube and green diagonally from the yellow cube",
        ],
    },
    "PLACE_INSIDE": {
        "tr": [
            "kırmızı, mavi ve yeşil küpleri kahverengi kabın içine topla",
            "kırmızı, mavi ve yeşil blokları açık kutunun içine tek tek bırak",
            "kahverengi kutuya kırmızı, mavi ve yeşil küpleri yerleştir",
            "kırmızı, mavi, yeşil küpleri kutunun içerisine doldur",
            "kırmızı, mavi ve yeşil blokları kahverengi haznenin içine taşı",
            "üç küpü (kırmızı, mavi, yeşil) kahverengi kutunun içine koy",
            "kırmızı, mavi ve yeşil blokları kabın içine sığdır",
            "kırmızı, mavi, yeşil küpleri masa üstündeki açık kutuya aktar",
            "kahverengi kabın içerisine kırmızı, mavi ve yeşil küpleri koy",
            "kırmızı, mavi ve yeşil blokları kutu içine yerleştir",
        ],
        "en": [
            "collect the red, blue, and green blocks inside the brown container",
            "drop red, blue, and green cubes into the hollow brown box",
            "place the red, blue, and green cubes inside the open box",
            "load red, blue, and green blocks into the brown box",
            "put the red, blue, and green cubes away inside the box",
            "pack red, blue, and green into the brown container on the table",
            "move red, blue, and green cubes so all three sit inside the brown box",
            "toss red, blue, and green blocks neatly inside the hollow box",
            "store the red, blue, and green cubes within the brown box",
            "transfer red, blue, and green into the open brown container",
        ],
    },
    "UNSTACK_SWAP": {
        "tr": [
            "kırmızı küp şu anda mavinin üzerinde duruyor; önce indirip maviyi kırmızının üstüne koy",
            "başlangıçta kırmızı mavinin üstünde; mavi küpü kırmızının tepesine yerleştir",
            "mavi küpü kırmızının üstüne çıkar, oysa kırmızı halihazırda mavinin üzerinde",
            "kırmızı zaten mavinin üstünde durduğu için yer değiştirip maviyi kırmızının üstüne al",
            "mavi bloğu kırmızının üzerine koy fakat kırmızı şu anda mavinin üstünde",
            "kırmızı halihazırda mavinin üstünde; bunları ters çevirip maviyi kırmızının üstüne koy",
            "mavi küp kırmızının üzerinde olsun ama kırmızı başlangıçta mavinin üstünde",
            "kırmızı küp zaten mavinin üstünde olduğundan önce ayır ve maviyi kırmızının üstüne bırak",
            "maviyi kırmızının üstüne yerleştir, ancak kırmızı şu anda mavinin üzerinde duruyor",
            "başlangıçta kırmızı mavinin tepesinde; maviyi kırmızının üstüne oturt",
        ],
        "en": [
            "red is currently sitting on blue; unstack them and put blue on top of red",
            "put the blue cube on red, even though red is already resting on blue",
            "since red initially sits atop blue, reverse them so blue ends up on red",
            "place blue atop red, while red is currently on top of blue",
            "red starts on blue; move red aside and stack blue onto red",
            "swap the vertical order so blue is on red, given that red is already on blue",
            "although red starts atop blue, place the blue block on top of the red block",
            "put blue onto red, however red is already stacked on blue",
            "red is already on blue; unstack it and place blue on top of red",
            "initially red sits on blue; stack the blue cube on top of the red cube",
        ],
    },
    "OBSTACLE_CLEARANCE": {
        "tr": [
            "mavi küpü engelin üzerinden geçirip kırmızı küpün üstüne koy",
            "ortadaki duvarı aşarak mavi bloğu kırmızı bloğun tepesine yerleştir",
            "bariyere çarpmadan mavi küpü kırmızı küpün üstüne taşı",
            "mor duvarın üzerinden atlatarak mavi küpü kırmızının üzerine bırak",
            "engel duvarının üstünden aşırıp mavi küpü kırmızı küpün üstüne istifle",
            "duvarı geçerek mavi bloğu kırmızının üstüne oturt",
            "aradaki engeli aşarak mavi küpü kırmızının tepesine koy",
            "bariyerin üzerinden geçirerek mavi küpü kırmızı küpün üzerine çıkar",
            "mor engel duvarının üzerinden mavi küpü kırmızı küpün üstüne yerleştir",
            "engelin üstünden mavi bloğu taşıyıp kırmızının üstüne koy",
        ],
        "en": [
            "carry the blue cube over the barrier and stack it onto the red cube",
            "lift blue above the obstacle wall and place it on top of red",
            "move the blue block across the purple divider onto the red block",
            "clear the wall in the middle and set blue atop red",
            "bring blue over the hurdle and stack it on the red cube",
            "transport the blue cube over the partition to rest on the red cube",
            "go over the obstacle wall to place blue on top of red",
            "hop the blue block over the barrier and stack it on red",
            "pass blue over the purple wall and put it onto the red cube",
            "lift the blue cube across the divider and stack it atop the red cube",
        ],
    },
}

UNSEEN_OOD = [
    ("tr", "yeşil küpü kırmızı ile mavi küplerin tam ortasına koy"),
    ("en", "put the green cube right at the midpoint between the red and blue cubes"),
    ("tr", "mavi küpü kırmızı küpten 15 santimetre uzağa yerleştir"),
    ("en", "place the blue cube 15 cm away from the red cube"),
    ("tr", "mavi küpü kırmızının üstüne, sarı küpü yeşilin üstüne koyarak iki ayrı kule yap"),
    ("en", "build two separate two-cube towers: blue on red and yellow on green"),
    ("tr", "kırmızı ve mavi küpleri kahverengi kutunun içine koy, sarı küpü de yeşilin üstüne çıkar"),
    ("en", "put red and blue inside the brown box and also stack yellow on top of green"),
    ("tr", "kırmızı, mavi ve yeşil küpleri masada üçgen oluşturacak şekilde diz"),
    ("en", "arrange the red, blue, and green cubes into a triangle on the table"),
    ("tr", "sarı küpü kırmızı ile yeşilin arasındaki orta noktaya bırak"),
    ("en", "move yellow halfway between red and green"),
    ("tr", "yeşil küpü mavi küpten tam 12 cm mesafeye koy"),
    ("en", "shift green to sit 12 cm away from blue"),
    ("tr", "iki küçük kule kur: biri kırmızı üstünde sarı, diğeri mavi üstünde yeşil"),
    ("en", "make two mini stacks side by side: yellow atop red and green atop blue"),
    ("tr", "mavi kutuyu kırmızı kutuya koy"),  # known Turkish ambiguity test!
    ("en", "put red inside the box and align green 15 cm from yellow"),
    ("tr", "dört küpü masada bir kare köşeleri gibi yerleştir"),
    ("en", "arrange all four blocks as corners of a square on the tabletop"),
]


def _expected_spec(fam: str) -> dict:
    if fam == "STACK_ORDERED":
        return {"ordered": ["blue_cube", "red_cube", "green_cube", "yellow_cube"]}
    if fam == "ALIGN_ROW":
        return {"ordered": ["red_cube", "blue_cube", "green_cube", "yellow_cube"]}
    if fam == "DIAGONAL_PAIR":
        return {"pairs": [("blue_cube", "red_cube"), ("green_cube", "yellow_cube")]}
    if fam == "PLACE_INSIDE":
        return {"ordered": ["red_cube", "blue_cube", "green_cube"], "container": "brown_box"}
    if fam == "UNSTACK_SWAP":
        return {"ordered": ["red_cube", "blue_cube"], "init": [["red_cube", "blue_cube"]]}
    if fam == "OBSTACLE_CLEARANCE":
        return {"ordered": ["red_cube", "blue_cube"], "obstacle": True}
    return {}


def _spec_exact(spec: TaskSpec, fam: str) -> bool:
    if fam == "UNKNOWN":
        return not spec.matched
    if not spec.matched or spec.canonical_type != fam:
        return False
    exp = _expected_spec(fam)
    if "ordered" in exp and spec.ordered_objects != exp["ordered"]:
        return False
    if "pairs" in exp and set(spec.relational_pairs) != set(exp["pairs"]):
        return False
    if "container" in exp and spec.target_container != exp["container"]:
        return False
    if "init" in exp and spec.initial_stacks != exp["init"]:
        return False
    if "obstacle" in exp and not spec.has_obstacle:
        return False
    return True


def _json_parse_batch(items: list[tuple[int, str, str, str]]) -> list[dict]:
    client = OpenAIChatClient()
    ont = CanonicalTaskOntology(llm_client=None)
    out = []
    for idx, fam, lang, cmd in items:
        r_spec = ont.parse(cmd)
        j_spec = llm_json_parse(client, cmd)
        out.append({
            "idx": idx, "true_family": fam, "lang": lang, "command": cmd,
            "rule_pred": r_spec.canonical_type if r_spec.matched else "UNKNOWN",
            "rule_family_ok": (r_spec.canonical_type == fam if fam != "UNKNOWN" else not r_spec.matched),
            "rule_exact_ok": _spec_exact(r_spec, fam),
            "json_pred": j_spec.canonical_type if j_spec.matched else "UNKNOWN",
            "json_family_ok": (j_spec.canonical_type == fam if fam != "UNKNOWN" else not j_spec.matched),
            "json_exact_ok": _spec_exact(j_spec, fam),
        })
    return out


def exp_parser_unseen(args):
    items = []
    idx = 0
    for fam, langs in UNSEEN_COMMANDS.items():
        for lang, cmds in langs.items():
            for cmd in cmds:
                items.append((idx, fam, lang, cmd))
                idx += 1
    for lang, cmd in UNSEEN_OOD:
        items.append((idx, "UNKNOWN", lang, cmd))
        idx += 1

    chunks = [items[i::args.workers] for i in range(args.workers) if items[i::args.workers]]
    ctx = multiprocessing.get_context("spawn")
    with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
        parts = list(pool.map(_json_parse_batch, chunks))
    recs = sorted([r for p in parts for r in p], key=lambda x: x["idx"])

    def summarise(prefix):
        known = [r for r in recs if r["true_family"] != "UNKNOWN"]
        ood = [r for r in recs if r["true_family"] == "UNKNOWN"]
        by_lang = {}
        for lg in ("tr", "en"):
            sub = [r for r in known if r["lang"] == lg]
            by_lang[lg] = {
                "n": len(sub),
                "family_ok": sum(r[f"{prefix}_family_ok"] for r in sub),
                "exact_ok": sum(r[f"{prefix}_exact_ok"] for r in sub),
            }
        cm = collections.defaultdict(lambda: collections.Counter())
        for r in recs:
            cm[r["true_family"]][r[f"{prefix}_pred"]] += 1
        return {
            "known_n": len(known),
            "known_family_ok": sum(r[f"{prefix}_family_ok"] for r in known),
            "known_exact_ok": sum(r[f"{prefix}_exact_ok"] for r in known),
            "known_exact_ci95": list(wilson_ci(sum(r[f"{prefix}_exact_ok"] for r in known), len(known))),
            "ood_n": len(ood),
            "ood_correctly_rejected_as_unknown": sum(r[f"{prefix}_family_ok"] for r in ood),
            "ood_misrouted": sum(not r[f"{prefix}_family_ok"] for r in ood),
            "by_language_known": by_lang,
            "confusion_matrix": {k: dict(v) for k, v in cm.items()},
        }

    payload = {
        "protocol": {"purpose": "M4/D.6: 140 unseen bilingual commands (120 known + 20 OOD) comparing rule parser vs LLM JSON schema parser."},
        "summary": {"rule_parser": summarise("rule"), "llm_json_parser": summarise("json")},
        "records": recs,
    }
    R._save("r2_parser_unseen", payload)
    print("[r2_parser_unseen] summary:", json.dumps(payload["summary"], indent=2), flush=True)


# ---------------------------------------------------------------------------
# 2. LLM JSON RoboTeach & Hybrid JSON Router on 180 known scenes
# ---------------------------------------------------------------------------
def _json_hybrid_worker(cfg: dict) -> dict:
    seeds, cmd, mode = cfg["seeds"], cfg["cmd"], cfg["mode"]  # "llm_json_rt" | "hybrid_router"
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)

    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    ont = CanonicalTaskOntology(llm_client=None)
    oracle = GroundTruthOracle(env)
    json_client = OpenAIChatClient()
    planner = ProgPrompt()
    cap = CaP(skills, physics_client_id=env.client)
    monitor = R.WallContactMonitor(env)
    monitor.install()

    gt_spec = ont.parse(cfg["canonical_cmd"])
    scene_cfg = gt_spec.to_scene_config()

    recs = []
    try:
        for seed in seeds:
            t0 = time.time()
            env.reset()
            env.randomize(scene_cfg, seed=seed)
            skills.home()
            skills.configure_params(priors)
            monitor.reset()
            parsed = llm_json_parse(json_client, cmd)
            checkpoints = ont.decompose_checkpoints(parsed) if parsed.matched else [cmd]
            ok_all, fail_code, used_template = True, "None", False
            for cp_idx, cp in enumerate(checkpoints):
                loc.clear_cache()
                objs, desc, _ = collect_scene(loc)
                if mode == "hybrid_router" and parsed.matched:
                    plan = R.deterministic_plan(parsed, cp_idx, priors)
                    used_template = True
                else:
                    plan = planner.plan(
                        task=cp, scene_description=desc, objects=objs, kinematic_priors=priors,
                        canonical_type=parsed.canonical_type if parsed.matched else None,
                        task_spec=(parsed if (parsed.matched and len(checkpoints) == 1) else None),
                    )
                if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                    ok_all, fail_code = False, cap.last_failure_code or "F_EXEC_SYNTAX"
                    skills.home()
                    break
                skills.home()
            gt = oracle.evaluate(gt_spec)
            success = bool(ok_all and gt["success"])
            if not success and fail_code == "None":
                fail_code = gt.get("failure_code", "F_XY_ALIGN")
            recs.append({
                "seed": seed, "success": success, "failure_code": fail_code,
                "parsed_family": parsed.canonical_type, "parsed_matched": parsed.matched,
                "used_template": used_template,
                "wall_contact_robot_steps": monitor.robot_hits, "wall_contact_cube_steps": monitor.cube_hits,
                "trial_time_s": round(time.time() - t0, 2), "final_poses": R._final_poses(env),
            })
    finally:
        env.close()
    p_stats = planner.client.get_stats() if hasattr(planner.client, "get_stats") else {}
    j_stats = json_client.get_stats()
    return {"records": recs, "planner_stats": p_stats, "json_stats": j_stats}


def exp_json_hybrid(args):
    payload = R._load("r2_json_and_hybrid")
    payload["protocol"] = {"purpose": "M2/D.6: End-to-end evaluation of LLM JSON parser + RoboTeach and Hybrid (template for known, LLM for unknown) on 180 known scenes."}
    res = payload.setdefault("results", {})
    ctx = multiprocessing.get_context("spawn")
    for mode in ("llm_json_rt", "hybrid_router"):
        for t_idx, item in enumerate(BENCHMARK_TASKS):
            tid = item["id"]
            if tid in res.get(mode, {}).get("rep1", {}):
                continue
            seeds = R._seeds(t_idx, args.trials)
            chunks = [seeds[i::args.workers] for i in range(args.workers) if seeds[i::args.workers]]
            t0 = time.time()
            with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                parts = list(pool.map(_json_hybrid_worker, [
                    {"seeds": ch, "cmd": item["synonym_tr"], "canonical_cmd": item["command_tr"], "mode": mode}
                    for ch in chunks
                ]))
            by_seed = {r["seed"]: r for p in parts for r in p["records"]}
            recs = [by_seed[s] for s in seeds]
            succ = sum(r["success"] for r in recs)
            cell = {
                "success": succ, "trials": len(recs), "ci95_pct": list(wilson_ci(succ, len(recs))),
                "records": recs, "elapsed_s": round(time.time() - t0, 1),
                "planner_calls": sum(p["planner_stats"].get("call_count", 0) for p in parts),
                "json_calls": sum(p["json_stats"].get("call_count", 0) for p in parts),
                "total_prompt_tokens": sum(p["planner_stats"].get("prompt_tokens", 0) + p["json_stats"].get("prompt_tokens", 0) for p in parts),
                "total_completion_tokens": sum(p["planner_stats"].get("completion_tokens", 0) + p["json_stats"].get("completion_tokens", 0) for p in parts),
            }
            res.setdefault(mode, {}).setdefault("rep1", {})[tid] = cell
            R._save("r2_json_and_hybrid", payload)
            print(f"[r2_json_hybrid] {tid:<22} {mode:<15} {succ:>2}/{len(recs)} ({cell['elapsed_s']:.0f}s)", flush=True)


# ---------------------------------------------------------------------------
# 3. Expanded Generalization v2: 5 tasks x 5 phrasings x 6 scenes = 150 scenes
# ---------------------------------------------------------------------------
GEN_V2_TASKS = [
    {
        "id": "T7_BETWEEN",
        "phrasings": [
            "yeşil küpü kırmızı ile mavi küplerin tam ortasına koy",
            "yeşil bloğu kırmızı ve mavi blokların arasındaki orta noktaya yerleştir",
            "kırmızı ile mavinin tam ortasına yeşil küpü bırak",
            "place the green cube midway between the red and blue cubes",
            "move the green block halfway between red and blue on the table",
        ],
    },
    {
        "id": "T8_DISTANCE",
        "phrasings": [
            "mavi küpü kırmızı küpten 15 santimetre uzağa yerleştir",
            "mavi bloğu kırmızı bloktan 15 cm mesafeye koy",
            "kırmızı küpten tam 15 cm uzaklıkta olacak biçimde mavi küpü taşı",
            "move the blue cube to 15 cm away from the red cube",
            "place the blue block at a distance of 15 cm from the red block",
        ],
    },
    {
        "id": "T9_TWO_STACKS",
        "phrasings": [
            "mavi küpü kırmızının üstüne, sarı küpü yeşilin üstüne koyarak iki ayrı kule yap",
            "iki ayrı kule oluştur: kırmızı üstünde mavi ve yeşil üstünde sarı",
            "maviyi kırmızının tepesine, sarıyı da yeşilin tepesine yerleştirerek iki ikili kule kur",
            "build two separate towers: blue on top of red, and yellow on top of green",
            "make two distinct two-cube stacks: blue atop red, yellow atop green",
        ],
    },
    {
        "id": "T10_BOX_AND_STACK",
        "phrasings": [
            "kırmızı ve mavi küpleri kahverengi kutunun içine koy, sarı küpü de yeşil küpün üstüne çıkar",
            "önce kırmızı ile maviyi kahverengi kutuya yerleştir, sonra sarıyı yeşilin üstüne istifle",
            "kahverengi kutunun içine kırmızı ve mavi küpleri bırak; masada sarı küpü yeşilin tepesine koy",
            "put the red and blue cubes inside the brown box and stack the yellow cube on top of the green cube",
            "place red and blue into the brown container, and also stack yellow atop green on the table",
        ],
    },
    {
        "id": "T11_TRIANGLE",
        "phrasings": [
            "kırmızı, mavi ve yeşil küpleri masada her kenarı 10 cm civarında olan bir üçgen şeklinde diz",
            "kırmızı, mavi ve yeşil blokları masa üstünde kenarları yaklaşık 10 cm olan üçgen köşelerine yerleştir",
            "üç küpü (kırmızı, mavi, yeşil) aralarında 10 cm mesafe olacak biçimde üçgen düzeninde koy",
            "arrange the red, blue, and green cubes on the table into a triangle with roughly 10 cm sides",
            "place red, blue, and green blocks at the vertices of a ~10 cm triangle on the tabletop",
        ],
    },
]


def evaluate_gen_v2(oracle: GroundTruthOracle, task_id: str) -> dict:
    if task_id in ("T7_BETWEEN", "T8_DISTANCE", "T9_TWO_STACKS"):
        return evaluate_new(oracle, task_id)
    fallen, name = oracle._any_fallen_off_table()
    if fallen:
        return {"success": False, "failure_code": "F_COLLISION", "reason": f"{name} fell off table"}
    if task_id == "T10_BOX_AND_STACK":
        box_ev = oracle._eval_inside(["red_cube", "blue_cube"], "brown_box")
        stk_ev = oracle._eval_stack(["green_cube", "yellow_cube"])
        ok = box_ev["success"] and stk_ev["success"]
        code = "None" if ok else (box_ev["failure_code"] if not box_ev["success"] else stk_ev["failure_code"])
        return {"success": ok, "failure_code": code, "reason": f"box: {box_ev['reason']}; stack: {stk_ev['reason']}"}
    if task_id == "T11_TRIANGLE":
        pts = [oracle._pose(c)[0] for c in ("red_cube", "blue_cube", "green_cube")]
        on_t = all(abs(p[2] - 0.445) < 0.025 for p in pts)
        d01 = math.hypot(pts[0][0] - pts[1][0], pts[0][1] - pts[1][1])
        d12 = math.hypot(pts[1][0] - pts[2][0], pts[1][1] - pts[2][1])
        d20 = math.hypot(pts[2][0] - pts[0][0], pts[2][1] - pts[0][1])
        sides_ok = all(0.070 <= d <= 0.145 for d in (d01, d12, d20))
        area = 0.5 * abs((pts[1][0] - pts[0][0]) * (pts[2][1] - pts[0][1]) - (pts[2][0] - pts[0][0]) * (pts[1][1] - pts[0][1]))
        ok = on_t and sides_ok and area >= 0.0020
        return {"success": ok, "failure_code": "None" if ok else "F_XY_ALIGN",
                "reason": f"sides={[round(d*1000,1) for d in (d01,d12,d20)]}mm, area={area*1e4:.1f}cm2"}
    raise ValueError(task_id)


def _gen_v2_worker(cfg: dict) -> dict:
    arm, task_id, pairs = cfg["arm"], cfg["task_id"], cfg["seed_cmd_pairs"]
    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=True)
    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    ont = CanonicalTaskOntology(llm_client=None)
    oracle = GroundTruthOracle(env)
    json_client = OpenAIChatClient() if arm == "hybrid_json_router" else None
    planner = None if arm == "rule_planner" else ProgPrompt()
    cap = CaP(skills, physics_client_id=env.client)

    recs = []
    try:
        for seed, p_idx, cmd in pairs:
            t0 = time.time()
            env.reset()
            env.randomize({"stacks": [], "inside_box": [], "has_obstacle": False}, seed=seed)
            skills.home()
            skills.configure_params(priors)

            if arm == "hybrid_json_router":
                spec = llm_json_parse(json_client, cmd)
                use_template = spec.matched
            else:
                spec = ont.parse(cmd)
                use_template = arm in ("roboteach", "rule_planner") and spec.matched

            checkpoints = ont.decompose_checkpoints(spec) if use_template else [cmd]
            ok_all, fail_code = True, "None"
            for cp_idx, cp in enumerate(checkpoints):
                loc.clear_cache()
                objs, desc, _ = collect_scene(loc)
                if arm == "rule_planner" or (arm == "hybrid_json_router" and use_template):
                    plan = R.deterministic_plan(spec, cp_idx, priors) if use_template else None
                else:
                    plan = planner.plan(
                        task=cp, scene_description=desc, objects=objs, kinematic_priors=priors,
                        canonical_type=spec.canonical_type if use_template else None,
                        task_spec=(spec if (use_template and len(checkpoints) == 1) else None),
                    )
                if not plan:
                    ok_all, fail_code = False, "F_NO_PLAN"
                    skills.home()
                    break
                if not cap.execute(plan, scorer=None, enable_step_integrity=False):
                    ok_all, fail_code = False, cap.last_failure_code or "F_EXEC_SYNTAX"
                    skills.home()
                    break
                skills.home()
            gt = evaluate_gen_v2(oracle, task_id)
            success = bool(ok_all and gt["success"])
            if not success and fail_code == "None":
                fail_code = gt["failure_code"]
            recs.append({
                "seed": seed, "phrasing_idx": p_idx, "success": success, "failure_code": fail_code,
                "parser_matched": spec.matched, "parser_type": spec.canonical_type, "used_template": use_template,
                "trial_time_s": round(time.time() - t0, 2),
            })
    finally:
        env.close()
    return {"records": recs}


def exp_gen_v2(args):
    payload = R._load("r2_generalization_v2")
    payload["protocol"] = {
        "purpose": "M4/D.6: Expanded generalization with 5 tasks (including compound Box+Stack and Triangle) x 5 bilingual phrasings x 6 scenes = 150 trials per arm.",
        "tasks": [t["id"] for t in GEN_V2_TASKS],
    }
    res = payload.setdefault("results", {})
    arms = ["roboteach", "llm_no_parser", "hybrid_json_router", "rule_planner"]
    ctx = multiprocessing.get_context("spawn")
    for t_idx, task in enumerate(GEN_V2_TASKS):
        tid = task["id"]
        pairs = []
        for p_idx, cmd in enumerate(task["phrasings"]):
            for k in range(6):
                pairs.append((8500 + t_idx * 100 + p_idx * 10 + k, p_idx, cmd))
        for arm in arms:
            if tid in res.get(arm, {}):
                continue
            chunks = [pairs[i::args.workers] for i in range(args.workers) if pairs[i::args.workers]]
            t0 = time.time()
            with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                parts = list(pool.map(_gen_v2_worker, [{"arm": arm, "task_id": tid, "seed_cmd_pairs": ch} for ch in chunks]))
            recs = sorted([r for p in parts for r in p["records"]], key=lambda x: x["seed"])
            succ = sum(r["success"] for r in recs)
            res.setdefault(arm, {})[tid] = {
                "success": succ, "trials": len(recs), "ci95_pct": list(wilson_ci(succ, len(recs))),
                "records": recs, "elapsed_s": round(time.time() - t0, 1),
            }
            R._save("r2_generalization_v2", payload)
            print(f"[r2_gen_v2] {tid:<18} {arm:<19} {succ:>2}/{len(recs)} ({res[arm][tid]['elapsed_s']:.0f}s)", flush=True)


# ---------------------------------------------------------------------------
# 4. k=1.2 LLM (D.7) + Closed-loop VLM baseline (F) + Open-weight Groq gpt-oss-120b (F)
# ---------------------------------------------------------------------------
def _k12_cl_worker(cfg: dict) -> dict:
    seeds, cmd, mode = cfg["seeds"], cfg["cmd"], cfg["mode"]  # "rt_k12" | "4cam_k12" | "closed_loop_vlm"
    cal_priors = cfg.get("priors") or dict(DEFAULT_KINEMATIC_PRIORS)
    cal_rules = cfg.get("rules")
    k_ray = float(cfg.get("k_ray", 0.82))

    env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
    camera = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(camera, env.object_dimensions)
    if abs(k_ray - 0.82) > 1e-6:
        orig_loc = loc.locate_detailed

        def loc_k(object_name, cached_frames=None):
            if object_name not in loc.object_dimensions:
                return None
            half = loc.object_dimensions[object_name].get("half_extents", [0.025, 0.025, 0.025])
            top_frame = cached_frames.get("top") if cached_frames is not None else None
            top_pts = loc._extract_view_cloud("top", object_name, frame=top_frame)
            if top_pts is not None and len(top_pts) >= 24:
                return orig_loc(object_name, cached_frames=cached_frames)
            fused, all_pts = [], []
            for vn in ("front_isometric", "side_isometric", "opposite_isometric"):
                lf = None
                if cached_frames is not None:
                    if vn not in cached_frames:
                        cached_frames[vn] = camera.capture_rgbd(vn)
                    lf = cached_frames[vn]
                pts = loc._extract_view_cloud(vn, object_name, frame=lf)
                if pts is None:
                    continue
                all_pts.append(pts)
                sm = np.median(pts, axis=0)
                eye = np.asarray(camera.VIEWS[vn]["eye"], dtype=np.float64)
                ray = sm[:2] - eye[:2]
                nrm = np.linalg.norm(ray)
                u = ray / nrm if nrm > 1e-6 else np.zeros(2)
                exy = sm[:2] + u * (half[0] * k_ray)
                ez = float(np.clip(np.median(pts[:, 2]), 0.445, loc.Z_MAX))
                fused.append([float(exy[0]), float(exy[1]), ez])
            if fused:
                pos = np.median(np.asarray(fused), axis=0).tolist()
                merged = np.concatenate(all_pts, axis=0)
                info = {"position": pos, "z_top": float(pos[2] + half[2]),
                        "bbox_min": np.percentile(merged, 5, axis=0).tolist(),
                        "bbox_max": np.percentile(merged, 95, axis=0).tolist(),
                        "occluded_from_top": True, "source_view": "multi_lateral"}
                loc._last_known[object_name] = list(pos)
                loc._last_metadata[object_name] = info
                return info
            return orig_loc(object_name, cached_frames=cached_frames)

        loc.locate_detailed = loc_k

    skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
    ont = CanonicalTaskOntology(llm_client=None)
    oracle = GroundTruthOracle(env)
    planner = ProgPrompt()
    scorer = VLMScorer(camera, model="gpt-6-luna", min_groq_interval_s=0.0) if mode == "closed_loop_vlm" else None
    cap = CaP(skills, physics_client_id=env.client)
    monitor = R.WallContactMonitor(env)
    monitor.install()

    spec = ont.parse(cfg["canonical_cmd"])
    eval_spec = ont.parse(cmd)
    scene_cfg = spec.to_scene_config()

    recs = []
    try:
        for seed in seeds:
            t0 = time.time()
            env.reset()
            env.randomize(scene_cfg, seed=seed)
            skills.home()
            priors = dict(cal_priors)
            priors["auto_safe_lift"] = mode in ("rt_k12", "closed_loop_vlm")
            skills.configure_params(priors)
            monitor.reset()

            if mode == "closed_loop_vlm":
                # Inner Monologue-style closed-loop replanning: up to 3 attempts with live aligned VLM feedback (NO parser!)
                tips = []
                attempts_used = 0
                for att in range(1, 4):
                    attempts_used = att
                    loc.clear_cache()
                    objs, desc, _ = collect_scene(loc)
                    plan = planner.plan(task=cmd, scene_description=desc, objects=objs,
                                        extra_instructions=tips or None, kinematic_priors=priors)
                    if plan:
                        cap.execute(plan, scorer=None, enable_step_integrity=False)
                    skills.home()
                    loc.clear_cache()
                    det = loc.locate_all_detailed()
                    vlm = scorer.evaluate(cmd, perceived_details=det, prefer_multimodal=True,
                                          allow_pointcloud_fallback=False, aligned_thresholds=True)
                    if vlm.get("success"):
                        break
                    fb = vlm.get("instruction") or vlm.get("issue") or "Adjust placement accurately"
                    tips.append(f"Attempt {att} failed ({vlm.get('failure_code')}): {fb}")
                gt = oracle.evaluate(spec)
                recs.append({
                    "seed": seed, "success": bool(gt["success"]), "failure_code": gt.get("failure_code", "None"),
                    "attempts": attempts_used, "wall_contact_robot_steps": monitor.robot_hits,
                    "wall_contact_cube_steps": monitor.cube_hits, "trial_time_s": round(time.time() - t0, 2),
                })
            else:
                use_ont = mode == "rt_k12"
                checkpoints = ont.decompose_checkpoints(eval_spec) if use_ont else [cmd]
                ok_all, fail_code = True, "None"
                for cp in checkpoints:
                    loc.clear_cache()
                    objs, desc, _ = collect_scene(loc)
                    plan = planner.plan(
                        task=cp, scene_description=desc, objects=objs, kinematic_priors=priors,
                        extra_instructions=cal_rules if use_ont else None,
                        canonical_type=eval_spec.canonical_type if use_ont else None,
                        task_spec=(eval_spec if (use_ont and len(checkpoints) == 1) else None),
                    )
                    if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                        ok_all, fail_code = False, cap.last_failure_code or "F_EXEC_SYNTAX"
                        skills.home()
                        break
                    skills.home()
                gt = oracle.evaluate(spec)
                success = bool(ok_all and gt["success"])
                if not success and fail_code == "None":
                    fail_code = gt.get("failure_code", "F_XY_ALIGN")
                recs.append({
                    "seed": seed, "success": success, "failure_code": fail_code,
                    "wall_contact_robot_steps": monitor.robot_hits, "wall_contact_cube_steps": monitor.cube_hits,
                    "trial_time_s": round(time.time() - t0, 2), "final_poses": R._final_poses(env),
                })
    finally:
        env.close()
    return {"records": recs}


def exp_k12_cl_open(args):
    cal = R._calibrated_settings()
    payload = R._load("r2_k12_cl_open")
    payload["protocol"] = {
        "purpose": "D.7 & F: k=1.2 end-to-end LLM sensitivity (180x2), Inner-Monologue-style closed-loop VLM baseline (180), and open-weight Groq openai/gpt-oss-120b paired control (30x2).",
    }
    res = payload.setdefault("results", {})
    ctx = multiprocessing.get_context("spawn")

    for mode, k_ray in (("rt_k12", 1.20), ("4cam_k12", 1.20), ("closed_loop_vlm", 0.82)):
        for t_idx, item in enumerate(BENCHMARK_TASKS):
            tid = item["id"]
            if tid in res.get(mode, {}).get("rep1", {}):
                continue
            seeds = R._seeds(t_idx, args.trials)
            chunks = [seeds[i::args.workers] for i in range(args.workers) if seeds[i::args.workers]]
            t0 = time.time()
            use_syn = mode == "rt_k12"
            with ProcessPoolExecutor(max_workers=len(chunks), mp_context=ctx) as pool:
                parts = list(pool.map(_k12_cl_worker, [{
                    "seeds": ch,
                    "cmd": item["synonym_tr"] if use_syn else item["command_tr"],
                    "canonical_cmd": item["command_tr"],
                    "mode": mode, "k_ray": k_ray,
                    "priors": cal[tid]["priors"] if use_syn else dict(DEFAULT_KINEMATIC_PRIORS),
                    "rules": cal[tid]["rules"] if use_syn else None,
                } for ch in chunks]))
            recs = sorted([r for p in parts for r in p["records"]], key=lambda x: x["seed"])
            succ = sum(r["success"] for r in recs)
            res.setdefault(mode, {}).setdefault("rep1", {})[tid] = {
                "success": succ, "trials": len(recs), "ci95_pct": list(wilson_ci(succ, len(recs))),
                "records": recs, "elapsed_s": round(time.time() - t0, 1),
            }
            R._save("r2_k12_cl_open", payload)
            print(f"[r2_k12_cl] {tid:<22} {mode:<16} {succ:>2}/{len(recs)} ({res[mode]['rep1'][tid]['elapsed_s']:.0f}s)", flush=True)

    # Open-weight Groq openai/gpt-oss-120b paired control (5 scenes x 6 tasks = 30 scenes per arm; 65 calls total < 98 req/day!)
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if groq_key and "openweight_done" not in payload:
        groq_client = Groq(api_key=groq_key, max_retries=0, timeout=30.0)
        env = RoboTeachEnv(headless=True, seed=500, include_container=True, include_obstacle=False)
        camera = SimCamera(headless=True, physics_client_id=env.client)
        loc = VisionLocator(camera, env.object_dimensions)
        skills = RobotSkills(env.robot_id, env.objects, loc, control_mode="pd", realtime=False, physics_client_id=env.client)
        ont = CanonicalTaskOntology(llm_client=None)
        oracle = GroundTruthOracle(env)
        planner = ProgPrompt(client=groq_client, model="openai/gpt-oss-120b")
        cap = CaP(skills, physics_client_id=env.client)
        monitor = R.WallContactMonitor(env)
        monitor.install()
        try:
            for arm in ("four_cameras_oss120b", "roboteach_oss120b"):
                use_ont = arm == "roboteach_oss120b"
                for t_idx, item in enumerate(BENCHMARK_TASKS):
                    tid = item["id"]
                    if tid in res.get(arm, {}).get("rep1", {}):
                        continue
                    seeds = R._seeds(t_idx, 5)
                    cmd = item["synonym_tr"] if use_ont else item["command_tr"]
                    spec = ont.parse(item["command_tr"])
                    eval_spec = ont.parse(cmd)
                    priors = dict(DEFAULT_KINEMATIC_PRIORS, auto_safe_lift=use_ont)
                    checkpoints = ont.decompose_checkpoints(eval_spec) if use_ont else [cmd]
                    recs = []
                    for seed in seeds:
                        t0 = time.time()
                        env.reset()
                        env.randomize(spec.to_scene_config(), seed=seed)
                        skills.home()
                        skills.configure_params(priors)
                        monitor.reset()
                        ok_all, fail_code = True, "None"
                        for cp in checkpoints:
                            time.sleep(6.5)  # stay comfortably under 8000 TPM on Groq
                            loc.clear_cache()
                            objs, desc, _ = collect_scene(loc)
                            plan = planner.plan(
                                task=cp, scene_description=desc, objects=objs, kinematic_priors=priors,
                                canonical_type=eval_spec.canonical_type if use_ont else None,
                                task_spec=(eval_spec if (use_ont and len(checkpoints) == 1) else None),
                            )
                            if not plan or not cap.execute(plan, scorer=None, enable_step_integrity=False):
                                ok_all, fail_code = False, cap.last_failure_code or "F_EXEC_SYNTAX"
                                skills.home()
                                break
                            skills.home()
                        gt = oracle.evaluate(spec)
                        success = bool(ok_all and gt["success"])
                        recs.append({
                            "seed": seed, "success": success,
                            "failure_code": "None" if success else (gt.get("failure_code") if fail_code == "None" else fail_code),
                            "wall_contact_robot_steps": monitor.robot_hits,
                            "wall_contact_cube_steps": monitor.cube_hits,
                            "trial_time_s": round(time.time() - t0, 2),
                        })
                    succ = sum(r["success"] for r in recs)
                    res.setdefault(arm, {}).setdefault("rep1", {})[tid] = {
                        "success": succ, "trials": len(recs), "ci95_pct": list(wilson_ci(succ, len(recs))), "records": recs,
                    }
                    R._save("r2_k12_cl_open", payload)
                    print(f"[r2_oss120b] {tid:<22} {arm:<21} {succ}/{len(recs)}", flush=True)
            payload["openweight_done"] = True
            R._save("r2_k12_cl_open", payload)
        finally:
            env.close()


EXPS = {
    "parser_unseen": exp_parser_unseen,
    "json_hybrid": exp_json_hybrid,
    "gen_v2": exp_gen_v2,
    "k12_cl_open": exp_k12_cl_open,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exp", required=True, choices=list(EXPS) + ["all"])
    ap.add_argument("--trials", type=int, default=30)
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    order = list(EXPS) if args.exp == "all" else [args.exp]
    for name in order:
        print(f"===== r2_p1: {name} =====", flush=True)
        EXPS[name](args)


if __name__ == "__main__":
    main()
