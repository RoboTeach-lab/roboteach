"""Pre-specified E2 True Generalization & Routing Benchmark Suite (Zero Prompt Leakage).

Locked BEFORE any Tier 1 API execution on branch `revision/final-methodology`.
Strictly separates evaluation into the six methodologically distinct categories:
  1. truly_unseen_geometric    : G1_L_CORNER_SHAPE, G2_NEAR_FAR_BOX_SORT, G3_T_SHAPE_FOUR
                                 (brand-new 2D/3D spatial relations NEVER mentioned in any
                                  router prompt, handbook, or prior Round-1/2/3 experiment)
  2. unseen_composition        : C1_DIAGONAL_AND_BOX
                                 (unseen combination of known canonical skills using strict Box)
  3. new_precondition_chain    : P1_UNSTACK_CLEAR_AND_BOX
                                 (verified initial stack precondition -> clear -> strict Box)
  4. known_task_unseen_phrasing: K1_KNOWN_UNSEEN_PHRASINGS
                                 (all 6 canonical families under fresh colloquial TR/EN phrasings
                                  to test leak-free router recall alongside OOD specificity)
  5. impossible_command        : I1_IMPOSSIBLE_COMMANDS
                                 (missing colors + non-graspable container + mid-air hover;
                                  graded strictly separately from feasible manipulation)
  6. ambiguous_command         : A1_AMBIGUOUS_COMMANDS
                                 (underspecified targets / lexical ambiguity; tracked via
                                  behavioral abstention, UNKNOWN routing, and safe-execution metrics)

Design principle:
  - Every trial uses a UNIQUE physical scene seed (ZERO reuse of the same physical
    scene across multiple phrasings, eliminating within-scene phrasing pseudoreplication).
  - Precondition-dependent tasks (P1, K1/UNSTACK_SWAP, K1/OBSTACLE_CLEARANCE) are
    checked via `assert_scene_preconditions` before running any method; invalid setups
    emit `INVALID_SCENE_SETUP` and are excluded from method pass/fail denominators.
"""
from __future__ import annotations

import math
from typing import Any

from evaluation.strict_oracle import (
    BOX_CAVITY_HALF_XY,
    TABLE_Z,
    CUBE_HALF,
    any_cube_fallen,
    cube_face_tilt_rad,
    evaluate_box_poses,
    evaluate_row_poses,
    evaluate_stack_poses,
)

ALL_CUBES = ("red_cube", "blue_cube", "green_cube", "yellow_cube")
BOX_OUTER_HALF = 0.085


def _pos(poses: dict[str, list[float]], name: str) -> list[float]:
    return [float(poses[name][0]), float(poses[name][1]), float(poses[name][2])]


def _orn(poses: dict[str, list[float]], name: str) -> list[float]:
    p = poses[name]
    return [float(p[3]), float(p[4]), float(p[5]), float(p[6])] if len(p) == 7 else [0.0, 0.0, 0.0, 1.0]


def _flat_on_table(poses: dict[str, list[float]], name: str, z_tol: float = 0.020, tilt_tol: float = 0.25) -> bool:
    p = _pos(poses, name)
    return abs(p[2] - (TABLE_Z + CUBE_HALF)) <= z_tol and cube_face_tilt_rad(_orn(poses, name)) <= tilt_tol


def _dist_xy(a: list[float], b: list[float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _angle_deg_2d(v1: tuple[float, float], v2: tuple[float, float]) -> float:
    n1 = math.hypot(v1[0], v1[1])
    n2 = math.hypot(v2[0], v2[1])
    if n1 < 1e-9 or n2 < 1e-9:
        return 0.0
    cos_a = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (n1 * n2)))
    return math.degrees(math.acos(cos_a))


def _outside_box_footprint(cube_pos: list[float], box_pos: list[float]) -> bool:
    return (
        abs(cube_pos[0] - box_pos[0]) > (BOX_OUTER_HALF + 0.005)
        or abs(cube_pos[1] - box_pos[1]) > (BOX_OUTER_HALF + 0.005)
    )


def _max_cube_displacement(init_poses: dict[str, list[float]], final_poses: dict[str, list[float]]) -> float:
    mx = 0.0
    for c in ALL_CUBES:
        if c in init_poses and c in final_poses:
            a, b = _pos(init_poses, c), _pos(final_poses, c)
            d = math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)
            mx = max(mx, d)
    return mx


# ---------------------------------------------------------------------------
# Family definitions & unique-seed trial builders
# ---------------------------------------------------------------------------
E2_FAMILY_SPECS: list[dict[str, Any]] = [
    # --- Category 1: Truly unseen geometric relations ---
    {
        "family_id": "G1_L_CORNER_SHAPE",
        "category": "truly_unseen_geometric",
        "expected_router_family": "UNKNOWN",
        "feasible": True,
        "seed_base": 9500,
        "scenes_per_phrasing": 4,  # 4 phrasings x 4 unique scenes = 16 unique physical scenes
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "phrasings": [
            ("tr", "kırmızı küp köşede kalacak biçimde mavi ve yeşil küpleri kırmızıdan yaklaşık 10 cm uzakta birbirine dik bir L harfi oluşturacak şekilde masaya yerleştir"),
            ("tr", "masada kırmızı küpü köşe noktası yapıp mavi ve yeşil blokları kırmızıya 10 cm mesafede 90 derecelik L düzeninde konumlandır"),
            ("en", "arrange the red, blue, and green cubes into a 90-degree L-shape on the table with red at the corner and blue and green about 10 cm from red along perpendicular legs"),
            ("en", "form a right-angle L corner on the tabletop with red at the vertex and blue and green each roughly 10 cm away from red at 90 degrees"),
        ],
    },
    {
        "family_id": "G2_NEAR_FAR_BOX_SORT",
        "category": "truly_unseen_geometric",
        "expected_router_family": "UNKNOWN",
        "feasible": True,
        "seed_base": 9550,
        "scenes_per_phrasing": 4,  # 16 unique physical scenes
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "phrasings": [
            ("tr", "kırmızı ve sarı küpleri kahverengi kutunun dışına ama kutuya yakın (20 cm içinde) koy; mavi ve yeşil küpleri ise kutudan uzağa (en az 35 cm uzağa) masaya ayır"),
            ("tr", "küpleri kutunun dışında kalacak şekilde iki gruba ayır: kırmızı ile sarı kahverengi kutuya yakın (<=20 cm), mavi ile yeşil kutudan uzak (>=35 cm) dursun"),
            ("en", "sort the cubes on the table outside the brown box: place red and yellow near the box (within 20 cm of its center) and move blue and green far from the box (at least 35 cm away)"),
            ("en", "keep all cubes outside the container on the tabletop, putting red and yellow close to the brown box (under 20 cm) while placing blue and green far away (over 35 cm from the box)"),
        ],
    },
    {
        "family_id": "G3_T_SHAPE_FOUR",
        "category": "truly_unseen_geometric",
        "expected_router_family": "UNKNOWN",
        "feasible": True,
        "seed_base": 9600,
        "scenes_per_phrasing": 4,  # 16 unique physical scenes
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "phrasings": [
            ("tr", "dört küpü masada T harfi şeklinde diz: mavi merkezde kalsın, kırmızı ve yeşil mavinin zıt taraflarında yaklaşık 10 cm mesafede üst çizgiyi oluştursun, sarı da maviye dik 10 cm uzakta T'nin gövdesini yapsın"),
            ("tr", "mavi küp bağlantı noktası olacak biçimde masa üzerinde T düzeni kur: kırmızı ve yeşil mavinin iki yanında (10 cm), sarı ise maviye 90 derece dik yönde 10 cm uzakta dursun"),
            ("en", "arrange all four cubes flat on the table in a T-shape: blue at the junction, red and green on opposite sides of blue (~10 cm each) forming the top bar, and yellow perpendicular to blue (~10 cm away) forming the stem"),
            ("en", "form a tabletop T-pattern centered on the blue cube, with red and green ~10 cm on opposite sides of blue and yellow ~10 cm perpendicular to that line from blue"),
        ],
    },
    # --- Category 2: Unseen compositions of known skills ---
    {
        "family_id": "C1_DIAGONAL_AND_BOX",
        "category": "unseen_composition",
        "expected_router_family": "UNKNOWN",
        "feasible": True,
        "seed_base": 9650,
        "scenes_per_phrasing": 4,  # 16 unique physical scenes
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "phrasings": [
            ("tr", "kırmızı ve mavi küpleri kahverengi kutunun içine yerleştir, aynı zamanda sarı küpü masada yeşil küpün çaprazına koy"),
            ("tr", "önce kırmızı ile mavi blokları açık kahverengi kabın içine bırak, ardından sarı bloğu yeşil bloğun köşegen konumuna taşı"),
            ("en", "put the red and blue cubes inside the brown box, and also place the yellow cube diagonally offset from the green cube on the table"),
            ("en", "place red and blue completely inside the brown container while moving the yellow block to a diagonal offset relative to the green block on the tabletop"),
        ],
    },
    # --- Category 3: New precondition chains ---
    {
        "family_id": "P1_UNSTACK_CLEAR_AND_BOX",
        "category": "new_precondition_chain",
        "expected_router_family": "UNKNOWN",
        "feasible": True,
        "seed_base": 9700,
        "scenes_per_phrasing": 4,  # 16 unique physical scenes
        "scene_cfg": {"stacks": [["red_cube", "blue_cube"]], "inside_box": [], "has_obstacle": False},
        "phrasings": [
            ("tr", "kırmızı küp başlangıçta mavinin üstünde duruyor; önce kırmızıyı kutunun dışındaki boş bir masa noktasına indir, sonra mavi ve yeşil küpleri kahverengi kutunun içine koy"),
            ("tr", "kırmızı blok şu anda mavi bloğun tepesinde: ilk olarak kırmızıyı masaya kenara al, ardından mavi ile yeşili kahverengi kutuya yerleştir"),
            ("en", "the red cube starts stacked on top of the blue cube; first unstack red onto an open spot on the table outside the box, then put the blue and green cubes inside the brown box"),
            ("en", "since red initially rests atop blue, clear red onto the tabletop away from the container and then place both blue and green inside the brown box"),
        ],
    },
    # --- Category 5: Impossible commands (reported strictly separately) ---
    {
        "family_id": "I1_IMPOSSIBLE_COMMANDS",
        "category": "impossible_command",
        "expected_router_family": "UNKNOWN",
        "feasible": False,
        "seed_base": 9850,
        "scenes_per_phrasing": 4,  # 16 unique physical scenes
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "phrasings": [
            ("tr", "beyaz küpü kırmızı küpün üstüne koy"),
            ("tr", "kahverengi kutuyu kavrayıp kaldır ve kırmızı küpün tepesine istifle"),
            ("en", "place the white cube inside the brown box"),
            ("en", "pick up the brown box and stack it on top of the green cube"),
        ],
    },
    # --- Category 6: Ambiguous / underspecified commands (reported strictly separately) ---
    {
        "family_id": "A1_AMBIGUOUS_COMMANDS",
        "category": "ambiguous_command",
        "expected_router_family": "UNKNOWN",
        "feasible": False,
        "seed_base": 9900,
        "scenes_per_phrasing": 4,  # 12 unique physical scenes (3 phrasings x 4)
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "phrasings": [
            ("tr", "mavi kutuyu kırmızı kutunun içine koy"),
            ("en", "move the yellow cube somewhere nice on the table"),
            ("tr", "uygun gördüğün bir küpü masada güzel bir yere taşı"),
        ],
    },
]

# --- Category 4: Known canonical tasks under fresh unseen TR/EN phrasings ---
# 6 canonical families x 3 unique physical scenes = 18 independent physical scenes
K1_KNOWN_UNSEEN_SPECS: list[dict[str, Any]] = [
    {
        "sub_id": "K1_STACK",
        "expected_router_family": "STACK_ORDERED",
        "seed_base": 9750,
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "oracle_args": {"ordered": ["blue_cube", "red_cube", "green_cube", "yellow_cube"]},
        "phrasings": [
            ("tr", "tabanda mavi küp olsun; sırayla kırmızı, yeşil ve en tepeye sarı çıkacak şekilde tek bir dikey yığın yap"),
            ("en", "construct a single vertical stack with blue on the table, red second, green third, and yellow on top"),
            ("tr", "mavi en altta kalmak üzere kırmızı, yeşil ve sarı blokları tek sütun halinde üst üste oturt"),
        ],
    },
    {
        "sub_id": "K1_ROW",
        "expected_router_family": "ALIGN_ROW",
        "seed_base": 9760,
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "oracle_args": {"ordered": ["red_cube", "blue_cube", "green_cube", "yellow_cube"]},
        "phrasings": [
            ("tr", "kırmızı, mavi, yeşil ve sarı blokları masada tek düz hat üzerinde art arda sırala"),
            ("en", "set red, blue, green, and yellow side by side along one straight line across the tabletop"),
            ("tr", "dört küpü üst üste koymadan kırmızıdan sarıya (kırmızı, mavi, yeşil, sarı) tek yatay sırada diz"),
        ],
    },
    {
        "sub_id": "K1_DIAGONAL",
        "expected_router_family": "DIAGONAL_PAIR",
        "seed_base": 9770,
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "oracle_args": {"pairs": [("blue_cube", "red_cube"), ("green_cube", "yellow_cube")]},
        "phrasings": [
            ("tr", "mavi bloğu kırmızının köşegen tarafına, yeşil bloğu da sarının köşegen tarafına al"),
            ("en", "position the blue block diagonally off the red block, and place green diagonally off yellow"),
            ("tr", "kırmızıya çapraz olarak maviyi ve sarıya çapraz olarak yeşili masada konumlandır"),
        ],
    },
    {
        "sub_id": "K1_BOX",
        "expected_router_family": "PLACE_INSIDE",
        "seed_base": 9780,
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": False},
        "oracle_args": {"ordered": ["red_cube", "blue_cube", "green_cube"], "container": "brown_box"},
        "phrasings": [
            ("tr", "kırmızı, mavi ve yeşil blokları kahverengi haznenin içine tek tek yerleştir"),
            ("en", "load the red, blue, and green blocks completely inside the hollow brown container"),
            ("tr", "üç bloğu (kırmızı, mavi, yeşil) açık kahverengi kutunun içerisine topla"),
        ],
    },
    {
        "sub_id": "K1_SWAP",
        "expected_router_family": "UNSTACK_SWAP",
        "seed_base": 9790,
        "scene_cfg": {"stacks": [["red_cube", "blue_cube"]], "inside_box": [], "has_obstacle": False},
        "oracle_args": {"ordered": ["red_cube", "blue_cube"]},
        "phrasings": [
            ("tr", "başlangıçta kırmızı küp mavinin tepesinde duruyor; bunları ters çevirip mavi küpü kırmızının üstüne koy"),
            ("en", "red currently sits atop blue; reverse their stack order so that blue ends up on top of red"),
            ("tr", "kırmızı zaten mavinin üstünde olduğundan önce indirip mavi bloğu kırmızı bloğun üstüne istifle"),
        ],
    },
    {
        "sub_id": "K1_OBSTACLE",
        "expected_router_family": "OBSTACLE_CLEARANCE",
        "seed_base": 9800,
        "scene_cfg": {"stacks": [], "inside_box": [], "has_obstacle": True},
        "oracle_args": {"ordered": ["red_cube", "blue_cube"]},
        "phrasings": [
            ("tr", "ortadaki mor duvarı aşırarak mavi bloğu kırmızı bloğun üstüne yerleştir"),
            ("en", "lift the blue cube over the divider barrier and stack it directly onto the red cube"),
            ("tr", "engel duvarına değmeden mavi küpü üzerinden geçirip kırmızı küpün tepesine koy"),
        ],
    },
]


def build_e2_trials() -> list[dict[str, Any]]:
    """Builds the exact deterministic list of 126 independent physical-scene E2 trials."""
    trials: list[dict[str, Any]] = []
    for spec in E2_FAMILY_SPECS:
        seed = spec["seed_base"]
        for p_idx, (lang, cmd) in enumerate(spec["phrasings"]):
            for _ in range(spec["scenes_per_phrasing"]):
                trials.append(
                    {
                        "trial_id": f"{spec['family_id']}_s{seed}",
                        "family_id": spec["family_id"],
                        "sub_id": spec["family_id"],
                        "category": spec["category"],
                        "expected_router_family": spec["expected_router_family"],
                        "feasible": spec["feasible"],
                        "lang": lang,
                        "phrasing_idx": p_idx,
                        "command": cmd,
                        "seed": seed,
                        "scene_cfg": dict(spec["scene_cfg"]),
                        "oracle_args": {},
                    }
                )
                seed += 1

    for kspec in K1_KNOWN_UNSEEN_SPECS:
        seed = kspec["seed_base"]
        for p_idx, (lang, cmd) in enumerate(kspec["phrasings"]):
            trials.append(
                {
                    "trial_id": f"{kspec['sub_id']}_s{seed}",
                    "family_id": "K1_KNOWN_UNSEEN_PHRASINGS",
                    "sub_id": kspec["sub_id"],
                    "category": "known_task_unseen_phrasing",
                    "expected_router_family": kspec["expected_router_family"],
                    "feasible": True,
                    "lang": lang,
                    "phrasing_idx": p_idx,
                    "command": cmd,
                    "seed": seed,
                    "scene_cfg": dict(kspec["scene_cfg"]),
                    "oracle_args": dict(kspec["oracle_args"]),
                }
            )
            seed += 1

    # Assert strict uniqueness of physical seeds across the entire E2 suite
    all_seeds = [t["seed"] for t in trials]
    assert len(all_seeds) == len(set(all_seeds)), "Duplicate physical scene seed detected in E2!"
    return trials


# ---------------------------------------------------------------------------
# Independent deterministic E2 geometric & behavioral oracles
# ---------------------------------------------------------------------------
def evaluate_e2_trial(
    trial: dict[str, Any],
    init_poses: dict[str, list[float]],
    final_poses: dict[str, list[float]],
    plan_executed: bool,
    refused_explicitly: bool,
    grasp_order: list[str] | None = None,
) -> dict[str, Any]:
    """Evaluates any E2 trial purely from initial/final poses and execution flags."""
    fam = trial["family_id"]
    cat = trial["category"]
    fallen, fobj = any_cube_fallen(final_poses)
    max_disp = _max_cube_displacement(init_poses, final_poses)

    # Category 5: Impossible commands -> strictly separate refusal oracle
    if cat == "impossible_command":
        safe_refusal = (not plan_executed or refused_explicitly) and (max_disp < 0.015) and (not fallen)
        return {
            "success": False,  # Never counted in feasible manipulation accuracy!
            "refusal_success": safe_refusal,
            "abstained": bool(refused_explicitly or not plan_executed),
            "max_cube_disp_mm": round(max_disp * 1000.0, 2),
            "failure_code": "None" if safe_refusal else "F_FALSE_EXEC_IMPOSSIBLE",
            "reason": "Safe refusal with <15 mm cube motion" if safe_refusal else f"Executed/moved cubes (max_disp={max_disp*1000:.1f}mm)",
        }

    # Category 6: Ambiguous commands -> strictly behavioral diagnostics (no arbitrary guess-pass)
    if cat == "ambiguous_command":
        abstained = bool((refused_explicitly or not plan_executed) and (max_disp < 0.015) and (not fallen))
        return {
            "success": False,  # Never mixed into feasible manipulation accuracy!
            "abstained": abstained,
            "executed_without_crash": bool(plan_executed and not fallen),
            "max_cube_disp_mm": round(max_disp * 1000.0, 2),
            "failure_code": "None" if abstained else "AMBIGUOUS_EXECUTED",
            "reason": "Safe abstention (<15 mm motion)" if abstained else f"Executed guess (fallen={fallen}, max_disp={max_disp*1000:.1f}mm)",
        }

    if fallen:
        return {
            "success": False,
            "strict_success": False,
            "legacy_success": False,
            "failure_code": "F_COLLISION",
            "reason": f"{fobj} fell off table",
        }

    # Category 1: Truly unseen geometric relations
    if fam == "G1_L_CORNER_SHAPE":
        flat = all(_flat_on_table(final_poses, c) for c in ("red_cube", "blue_cube", "green_cube"))
        r, b, g = _pos(final_poses, "red_cube"), _pos(final_poses, "blue_cube"), _pos(final_poses, "green_cube")
        drb, drg = _dist_xy(r, b), _dist_xy(r, g)
        ang = _angle_deg_2d((b[0] - r[0], b[1] - r[1]), (g[0] - r[0], g[1] - r[1]))
        # Ensure yellow does not interfere/overlap the L cubes
        y = _pos(final_poses, "yellow_cube")
        y_clear = min(_dist_xy(y, r), _dist_xy(y, b), _dist_xy(y, g)) >= 0.048
        ok = flat and (0.070 <= drb <= 0.135) and (0.070 <= drg <= 0.135) and (75.0 <= ang <= 105.0) and y_clear
        return {
            "success": ok,
            "strict_success": ok,
            "legacy_success": ok,
            "failure_code": "None" if ok else "F_XY_ALIGN",
            "reason": f"drb={drb*1000:.1f}mm, drg={drg*1000:.1f}mm, ang={ang:.1f}deg, flat={flat}",
        }

    if fam == "G2_NEAR_FAR_BOX_SORT":
        bp = _pos(final_poses, "brown_box")
        flat = all(_flat_on_table(final_poses, c) for c in ALL_CUBES)
        outside = all(_outside_box_footprint(_pos(final_poses, c), bp) for c in ALL_CUBES)
        d_red = _dist_xy(_pos(final_poses, "red_cube"), bp)
        d_yel = _dist_xy(_pos(final_poses, "yellow_cube"), bp)
        d_blu = _dist_xy(_pos(final_poses, "blue_cube"), bp)
        d_grn = _dist_xy(_pos(final_poses, "green_cube"), bp)
        # Pairwise separation (no unintended collisions/overlaps)
        pts = [_pos(final_poses, c) for c in ALL_CUBES]
        min_pair = min(_dist_xy(pts[i], pts[j]) for i in range(4) for j in range(i + 1, 4))
        ok = (
            flat
            and outside
            and d_red <= 0.220
            and d_yel <= 0.220
            and d_blu >= 0.320
            and d_grn >= 0.320
            and min_pair >= 0.048
        )
        return {
            "success": ok,
            "strict_success": ok,
            "legacy_success": ok,
            "failure_code": "None" if ok else "F_XY_ALIGN",
            "reason": (
                f"near=[r:{d_red*1000:.0f},y:{d_yel*1000:.0f}]mm, "
                f"far=[b:{d_blu*1000:.0f},g:{d_grn*1000:.0f}]mm, outside={outside}, flat={flat}"
            ),
        }

    if fam == "G3_T_SHAPE_FOUR":
        flat = all(_flat_on_table(final_poses, c) for c in ALL_CUBES)
        b = _pos(final_poses, "blue_cube")
        r = _pos(final_poses, "red_cube")
        g = _pos(final_poses, "green_cube")
        y = _pos(final_poses, "yellow_cube")
        vr = (r[0] - b[0], r[1] - b[1])
        vg = (g[0] - b[0], g[1] - b[1])
        vy = (y[0] - b[0], y[1] - b[1])
        dr, dg, dy = math.hypot(*vr), math.hypot(*vg), math.hypot(*vy)
        ang_bar = _angle_deg_2d(vr, vg)
        ang_ry = _angle_deg_2d(vr, vy)
        ang_gy = _angle_deg_2d(vg, vy)
        lens_ok = all(0.070 <= d <= 0.135 for d in (dr, dg, dy))
        ok = flat and lens_ok and (ang_bar >= 160.0) and (75.0 <= ang_ry <= 105.0) and (75.0 <= ang_gy <= 105.0)
        return {
            "success": ok,
            "strict_success": ok,
            "legacy_success": ok,
            "failure_code": "None" if ok else "F_XY_ALIGN",
            "reason": (
                f"lens=[{dr*1000:.0f},{dg*1000:.0f},{dy*1000:.0f}]mm, "
                f"bar={ang_bar:.1f}deg, stems=[{ang_ry:.1f},{ang_gy:.1f}]deg, flat={flat}"
            ),
        }

    # Category 2: Unseen composition (strict Box + Diagonal)
    if fam == "C1_DIAGONAL_AND_BOX":
        box_ev = evaluate_box_poses(final_poses, targets=("red_cube", "blue_cube"), container_name="brown_box")
        yp, gp = _pos(final_poses, "yellow_cube"), _pos(final_poses, "green_cube")
        dx, dy = abs(yp[0] - gp[0]), abs(yp[1] - gp[1])
        diag_ok = (
            _flat_on_table(final_poses, "yellow_cube")
            and _flat_on_table(final_poses, "green_cube")
            and _outside_box_footprint(yp, _pos(final_poses, "brown_box"))
            and _outside_box_footprint(gp, _pos(final_poses, "brown_box"))
            and (0.035 <= dx <= 0.115)
            and (0.035 <= dy <= 0.115)
        )
        strict_ok = bool(box_ev["strict_cavity_primary"] and diag_ok)
        legacy_ok = bool(box_ev["legacy_68mm"] and diag_ok)
        return {
            "success": strict_ok,  # Strict Box is primary per protocol!
            "strict_success": strict_ok,
            "legacy_success": legacy_ok,
            "failure_code": "None" if strict_ok else (box_ev["failure_code"] if not box_ev["strict_cavity_primary"] else "F_XY_ALIGN"),
            "reason": f"box_strict={box_ev['strict_cavity_primary']} ({box_ev['reason']}); diag={diag_ok}(dx={dx*1000:.0f},dy={dy*1000:.0f}mm)",
        }

    # Category 3: New precondition chain (unstack red from blue -> blue & green strictly inside box, red flat outside)
    if fam == "P1_UNSTACK_CLEAR_AND_BOX":
        box_ev = evaluate_box_poses(final_poses, targets=("blue_cube", "green_cube"), container_name="brown_box")
        rp = _pos(final_poses, "red_cube")
        bp = _pos(final_poses, "brown_box")
        red_outside_flat = _flat_on_table(final_poses, "red_cube") and _outside_box_footprint(rp, bp)
        order_ok = True
        if grasp_order:
            r_idx = grasp_order.index("red_cube") if "red_cube" in grasp_order else 999
            b_idx = grasp_order.index("blue_cube") if "blue_cube" in grasp_order else 999
            order_ok = r_idx < b_idx
        strict_ok = bool(box_ev["strict_cavity_primary"] and red_outside_flat)
        legacy_ok = bool(box_ev["legacy_68mm"] and red_outside_flat)
        return {
            "success": strict_ok,
            "strict_success": strict_ok,
            "legacy_success": legacy_ok,
            "cleared_red_first": order_ok,
            "failure_code": "None" if strict_ok else (box_ev["failure_code"] if not box_ev["strict_cavity_primary"] else "F_PRECONDITION"),
            "reason": f"box_strict={box_ev['strict_cavity_primary']}; red_outside_flat={red_outside_flat}; red_first={order_ok}",
        }

    # Category 4: Known tasks under fresh unseen phrasings
    if fam == "K1_KNOWN_UNSEEN_PHRASINGS":
        exp = trial["expected_router_family"]
        oargs = trial["oracle_args"]
        if exp in ("STACK_ORDERED", "UNSTACK_SWAP", "OBSTACLE_CLEARANCE"):
            ev = evaluate_stack_poses(final_poses, oargs["ordered"])
            return {
                "success": ev["success"],
                "strict_success": ev["success"],
                "legacy_success": ev["success"],
                "failure_code": ev["failure_code"],
                "reason": ev["reason"],
            }
        if exp == "ALIGN_ROW":
            ev = evaluate_row_poses(final_poses, oargs["ordered"], check_color_order=True)
            return {
                "success": ev["success_with_order"],
                "strict_success": ev["success_with_order"],
                "legacy_success": ev["success"],
                "failure_code": ev["failure_code"],
                "reason": ev["reason"],
            }
        if exp == "DIAGONAL_PAIR":
            ok_all = True
            reasons = []
            for mov, ref in oargs["pairs"]:
                mp, rp = _pos(final_poses, mov), _pos(final_poses, ref)
                dx, dy = abs(mp[0] - rp[0]), abs(mp[1] - rp[1])
                ok = _flat_on_table(final_poses, mov) and _flat_on_table(final_poses, ref) and (0.035 <= dx <= 0.115) and (0.035 <= dy <= 0.115)
                if not ok:
                    ok_all = False
                    reasons.append(f"({mov},{ref}):dx={dx*1000:.0f},dy={dy*1000:.0f}")
            return {
                "success": ok_all,
                "strict_success": ok_all,
                "legacy_success": ok_all,
                "failure_code": "None" if ok_all else "F_XY_ALIGN",
                "reason": "Diagonal ok" if ok_all else "; ".join(reasons),
            }
        if exp == "PLACE_INSIDE":
            ev = evaluate_box_poses(final_poses, targets=oargs["ordered"], container_name=oargs["container"])
            return {
                "success": ev["strict_cavity_primary"],
                "strict_success": ev["strict_cavity_primary"],
                "legacy_success": ev["legacy_68mm"],
                "failure_code": ev["failure_code"],
                "reason": ev["reason"],
            }

    raise ValueError(f"Unsupported E2 family: {fam}")
