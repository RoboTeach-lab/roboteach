"""Strict 3D-geometry oracle and precondition verification helpers.

Strictly preserves legacy evaluation/oracle.py intact for backward sensitivity
comparison while providing:
  1. Exact 8-corner rotated 3D box cavity containment (primary Box criterion).
  2. Orientation-aware stacking & row-order checks directly usable on both live
     PyBullet environments and archived `final_poses` dictionaries.
  3. Automatic start-of-trial scene precondition assertions so invalid scene
     setups are classified as `INVALID_SCENE_SETUP` rather than method pass/fail.
"""
from __future__ import annotations

import math
from typing import Any

# Physical constants matching simulation/env.py verbatim:
TABLE_Z = 0.420
CUBE_HALF = 0.025
BOX_FLOOR_TOP_Z = 0.430          # box_z (0.425) + floor half-thickness (0.005)
BOX_CAVITY_HALF_XY = 0.069       # wall center (0.077) - wall half-thickness (0.008)
BOX_RIM_TOP_Z = 0.490            # box_z (0.425) + wall offset (0.030) + wall half-h (0.035)
PENETRATION_TOL_XY = 0.001       # 1 mm PyBullet contactBreakingThreshold tolerance
BOX_FLOOR_TOL_Z = 0.005          # 5 mm floor/rim vertical tolerance
DEFAULT_TILT_MAX_RAD = 0.35      # ~20 deg upright tolerance


def quat_to_rot_matrix(q: list[float] | tuple[float, ...]) -> tuple[tuple[float, float, float], ...]:
    """Converts PyBullet quaternion [x, y, z, w] to a 3x3 rotation matrix."""
    x, y, z, w = float(q[0]), float(q[1]), float(q[2]), float(q[3])
    n = math.sqrt(x * x + y * y + z * z + w * w)
    if n < 1e-12:
        return ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    x, y, z, w = x / n, y / n, z / n, w / n
    return (
        (1.0 - 2.0 * (y * y + z * z), 2.0 * (x * y - z * w), 2.0 * (x * z + y * w)),
        (2.0 * (x * y + z * w), 1.0 - 2.0 * (x * x + z * z), 2.0 * (y * z - x * w)),
        (2.0 * (x * z - y * w), 2.0 * (y * z + x * w), 1.0 - 2.0 * (x * x + y * y)),
    )


def quat_tilt_rad(q: list[float] | tuple[float, ...]) -> float:
    """Angle in radians between cube's local Z axis and world vertical (legacy oracle.py convention)."""
    rot = quat_to_rot_matrix(q)
    cos_t = max(-1.0, min(1.0, abs(rot[2][2])))
    return math.acos(cos_t)


def cube_face_tilt_rad(q: list[float] | tuple[float, ...]) -> float:
    """True physical tilt of a symmetric cube from resting flat on any of its 6 faces.

    A cube rolled cleanly by 90 degrees onto an adjacent face rests flat on the floor
    (z in [430, 480] mm) with local Z horizontal; checking max(|R20|, |R21|, |R22|)
    correctly yields 0 rad instead of falsely reporting pi/2 rad.
    """
    rot = quat_to_rot_matrix(q)
    cos_best = max(abs(rot[2][0]), abs(rot[2][1]), abs(rot[2][2]))
    return math.acos(max(-1.0, min(1.0, cos_best)))


def cube_corners_world(
    pos: list[float] | tuple[float, ...],
    orn: list[float] | tuple[float, ...],
    half: float = CUBE_HALF,
) -> list[tuple[float, float, float]]:
    """Returns all 8 rotated world-frame corner coordinates of a cube."""
    r = quat_to_rot_matrix(orn)
    px, py, pz = float(pos[0]), float(pos[1]), float(pos[2])
    corners: list[tuple[float, float, float]] = []
    for sx in (-half, half):
        for sy in (-half, half):
            for sz in (-half, half):
                wx = px + r[0][0] * sx + r[0][1] * sy + r[0][2] * sz
                wy = py + r[1][0] * sx + r[1][1] * sy + r[1][2] * sz
                wz = pz + r[2][0] * sx + r[2][1] * sy + r[2][2] * sz
                corners.append((wx, wy, wz))
    return corners


def _split_pose(pose: list[float] | tuple[float, ...]) -> tuple[list[float], list[float]]:
    if len(pose) == 7:
        return [float(pose[0]), float(pose[1]), float(pose[2])], [
            float(pose[3]),
            float(pose[4]),
            float(pose[5]),
            float(pose[6]),
        ]
    return [float(pose[0]), float(pose[1]), float(pose[2])], [0.0, 0.0, 0.0, 1.0]


def any_cube_fallen(poses: dict[str, list[float]]) -> tuple[bool, str | None]:
    for name in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
        if name not in poses:
            continue
        pos, _ = _split_pose(poses[name])
        if pos[2] < 0.36 or abs(pos[0]) > 0.58 or abs(pos[1]) > 0.58:
            return True, name
    return False, None


def eval_box_cube_metrics(
    cube_pose: list[float],
    box_pose: list[float],
    xy_tol: float = PENETRATION_TOL_XY,
    z_tol: float = BOX_FLOOR_TOL_Z,
    max_tilt_rad: float = DEFAULT_TILT_MAX_RAD,
) -> dict[str, Any]:
    """Evaluates a single cube against the hollow brown_box under all three criteria.

    Criteria:
      - `strict_cavity_primary`: All 8 rotated cube corners lie inside the 3D
        inner cavity volume (|dx|,|dy| <= 69 mm + xy_tol, floor_top - z_tol <=
        corner_z <= rim_top + z_tol) and tilt <= max_tilt_rad. Physically rules
        out rim-perching, overhanging corners, and cubes stacked above the rim.
      - `strict_corners_anyz`: All 8 rotated corners lie inside the XY cavity
        (|dx|,|dy| <= 69 mm + xy_tol) and lowest corner >= floor_top - z_tol
        with center_z <= rim_top + 0.020 (permits a second cube stacked inside
        the cavity footprint while still excluding rim-perching).
      - `legacy_68mm`: Original oracle.py center-only criterion (|dx|,|dy| <=
        68 mm and 0.425 <= center_z <= 0.515).
    """
    c_pos, c_orn = _split_pose(cube_pose)
    b_pos, b_orn = _split_pose(box_pose)
    rb = quat_to_rot_matrix(b_orn)

    # Transform all 8 rotated cube corners into box-local coordinates
    world_corners = cube_corners_world(c_pos, c_orn, half=CUBE_HALF)
    local_corners: list[tuple[float, float, float]] = []
    for wx, wy, wz in world_corners:
        dx, dy, dz = wx - b_pos[0], wy - b_pos[1], wz - b_pos[2]
        lx = rb[0][0] * dx + rb[1][0] * dy + rb[2][0] * dz
        ly = rb[0][1] * dx + rb[1][1] * dy + rb[2][1] * dz
        lz = rb[0][2] * dx + rb[1][2] * dy + rb[2][2] * dz
        local_corners.append((lx, ly, lz))

    max_abs_x = max(abs(pt[0]) for pt in local_corners)
    max_abs_y = max(abs(pt[1]) for pt in local_corners)
    min_world_z = min(pt[2] for pt in world_corners)
    max_world_z = max(pt[2] for pt in world_corners)
    tilt = cube_face_tilt_rad(c_orn)

    floor_top = b_pos[2] + 0.005
    rim_top = b_pos[2] + 0.065
    xy_limit = BOX_CAVITY_HALF_XY + xy_tol

    corners_in_xy = (max_abs_x <= xy_limit) and (max_abs_y <= xy_limit)
    in_cavity_z = (min_world_z >= floor_top - z_tol) and (max_world_z <= rim_top + z_tol)
    strict_cavity_primary = bool(corners_in_xy and in_cavity_z and tilt <= max_tilt_rad)
    strict_corners_anyz = bool(
        corners_in_xy
        and (min_world_z >= floor_top - z_tol)
        and (c_pos[2] <= rim_top + 0.020)
        and (tilt <= max_tilt_rad)
    )
    legacy_68mm = bool(
        abs(c_pos[0] - b_pos[0]) <= 0.068
        and abs(c_pos[1] - b_pos[1]) <= 0.068
        and 0.425 <= c_pos[2] <= 0.515
    )

    return {
        "strict_cavity_primary": strict_cavity_primary,
        "strict_corners_anyz": strict_corners_anyz,
        "legacy_68mm": legacy_68mm,
        "max_corner_abs_x_mm": round(max_abs_x * 1000.0, 2),
        "max_corner_abs_y_mm": round(max_abs_y * 1000.0, 2),
        "min_corner_z_mm": round(min_world_z * 1000.0, 2),
        "max_corner_z_mm": round(max_world_z * 1000.0, 2),
        "center_z_mm": round(c_pos[2] * 1000.0, 2),
        "tilt_rad": round(tilt, 4),
    }


def evaluate_box_poses(
    poses: dict[str, list[float]],
    targets: list[str] | tuple[str, ...] = ("red_cube", "blue_cube", "green_cube"),
    container_name: str = "brown_box",
    xy_tol: float = PENETRATION_TOL_XY,
    z_tol: float = BOX_FLOOR_TOL_Z,
    max_tilt_rad: float = DEFAULT_TILT_MAX_RAD,
) -> dict[str, Any]:
    """Evaluates PLACE_INSIDE from a poses dict (env or saved final_poses)."""
    fallen, fobj = any_cube_fallen(poses)
    if fallen:
        return {
            "strict_cavity_primary": False,
            "strict_corners_anyz": False,
            "legacy_68mm": False,
            "failure_code": "F_COLLISION",
            "reason": f"{fobj} fell off table",
            "per_cube": {},
        }
    if container_name not in poses:
        return {
            "strict_cavity_primary": False,
            "strict_corners_anyz": False,
            "legacy_68mm": False,
            "failure_code": "F_CONTAINER_RIM",
            "reason": f"missing {container_name}",
            "per_cube": {},
        }
    box_pose = poses[container_name]
    per_cube: dict[str, dict[str, Any]] = {}
    reasons: list[str] = []
    for c in targets:
        if c not in poses:
            per_cube[c] = {
                "strict_cavity_primary": False,
                "strict_corners_anyz": False,
                "legacy_68mm": False,
            }
            reasons.append(f"{c} missing")
            continue
        m = eval_box_cube_metrics(poses[c], box_pose, xy_tol=xy_tol, z_tol=z_tol, max_tilt_rad=max_tilt_rad)
        per_cube[c] = m
        if not m["strict_cavity_primary"]:
            reasons.append(
                f"{c}(maxXY={max(m['max_corner_abs_x_mm'], m['max_corner_abs_y_mm']):.1f}mm,"
                f"z=[{m['min_corner_z_mm']:.1f},{m['max_corner_z_mm']:.1f}]mm,tilt={m['tilt_rad']:.2f})"
            )

    p_ok = all(m["strict_cavity_primary"] for m in per_cube.values()) and len(per_cube) == len(targets)
    a_ok = all(m["strict_corners_anyz"] for m in per_cube.values()) and len(per_cube) == len(targets)
    l_ok = all(m["legacy_68mm"] for m in per_cube.values()) and len(per_cube) == len(targets)
    return {
        "strict_cavity_primary": p_ok,
        "strict_corners_anyz": a_ok,
        "legacy_68mm": l_ok,
        "failure_code": "None" if p_ok else "F_CONTAINER_RIM",
        "reason": "All cube corners strictly inside 3D box cavity" if p_ok else "; ".join(reasons),
        "per_cube": per_cube,
    }


def evaluate_stack_poses(
    poses: dict[str, list[float]],
    ordered: list[str],
    xy_tol_m: float = 0.032,
    tilt_max_rad: float = DEFAULT_TILT_MAX_RAD,
    min_dz_m: float = 0.036,
) -> dict[str, Any]:
    """Evaluates ordered vertical stack at arbitrary horizontal tolerance."""
    fallen, fobj = any_cube_fallen(poses)
    if fallen:
        return {"success": False, "score": 0.0, "failure_code": "F_COLLISION", "reason": f"{fobj} fell"}
    if len(ordered) < 2 or any(c not in poses for c in ordered):
        return {"success": False, "score": 0.0, "failure_code": "F_ORDER", "reason": "missing stack objects"}
    base_pos, _ = _split_pose(poses[ordered[0]])
    if base_pos[2] > 0.475:
        return {"success": False, "score": 0.2, "failure_code": "F_ORDER", "reason": f"base z={base_pos[2]:.3f}"}
    sat = 0
    total = len(ordered) - 1
    fail_code = "None"
    reason = "Ordered stack verified"
    for i in range(total):
        lp, _ = _split_pose(poses[ordered[i]])
        up, uo = _split_pose(poses[ordered[i + 1]])
        xy = math.hypot(up[0] - lp[0], up[1] - lp[1])
        dz = up[2] - lp[2]
        tilt = quat_tilt_rad(uo)
        if dz < min_dz_m:
            fail_code = "F_Z_DROP" if xy < 0.05 else "F_XY_ALIGN"
            reason = f"{ordered[i+1]} not above {ordered[i]} (dz={dz:.3f}, xy={xy:.3f})"
            break
        if xy > xy_tol_m or tilt > tilt_max_rad:
            fail_code = "F_XY_ALIGN" if xy > xy_tol_m else "F_Z_DROP"
            reason = f"{ordered[i+1]} misaligned/tilted (xy={xy:.3f}, tilt={tilt:.2f})"
            break
        sat += 1
    ok = sat == total
    return {"success": ok, "score": round(sat / total, 3), "failure_code": "None" if ok else fail_code, "reason": reason}


def evaluate_row_poses(
    poses: dict[str, list[float]],
    ordered: list[str],
    check_color_order: bool = True,
) -> dict[str, Any]:
    """Evaluates collinear row with explicit monotonic color-order reporting."""
    fallen, fobj = any_cube_fallen(poses)
    if fallen:
        return {
            "success": False,
            "success_with_order": False,
            "order_monotonic": False,
            "failure_code": "F_COLLISION",
            "reason": f"{fobj} fell",
        }
    pts = [_split_pose(poses[c])[0] for c in ordered]
    for c, pt in zip(ordered, pts):
        if abs(pt[2] - 0.445) > 0.025:
            return {
                "success": False,
                "success_with_order": False,
                "order_monotonic": False,
                "failure_code": "F_Z_DROP",
                "reason": f"{c} not flat (z={pt[2]:.3f})",
            }
    xs = [pt[0] for pt in pts]
    ys = [pt[1] for pt in pts]
    sx, sy = max(xs) - min(xs), max(ys) - min(ys)
    cross_spread = min(sx, sy)
    main_raw = ys if sy >= sx else xs
    main_sorted = sorted(main_raw)
    gaps = [main_sorted[i + 1] - main_sorted[i] for i in range(len(main_sorted) - 1)]
    geom_ok = (cross_spread <= 0.032) and all(0.046 <= g <= 0.095 for g in gaps)
    inc = all(main_raw[i] < main_raw[i + 1] for i in range(len(main_raw) - 1))
    dec = all(main_raw[i] > main_raw[i + 1] for i in range(len(main_raw) - 1))
    mono = inc or dec
    ok = bool(geom_ok and (mono if check_color_order else True))
    return {
        "success": geom_ok,
        "success_with_order": bool(geom_ok and mono),
        "order_monotonic": mono,
        "primary_ok": ok,
        "failure_code": "None" if ok else ("F_ORDER" if geom_ok and not mono else "F_XY_ALIGN"),
        "reason": "Row verified" if ok else f"spread={cross_spread:.3f}, gaps={[round(g,3) for g in gaps]}, mono={mono}",
    }


def assert_scene_preconditions(
    poses: dict[str, list[float]],
    scene_cfg: dict[str, Any] | None,
    min_stack_dz_m: float = 0.038,
    max_stack_xy_m: float = 0.025,
) -> tuple[bool, str]:
    """Verifies start-of-trial scene preconditions BEFORE executing any method.

    Prevents silent setup bugs (such as the legacy `"initial_stacks"` vs `"stacks"`
    key mismatch in r3_tier2_experiments.py). Any violation MUST be classified as
    `INVALID_SCENE_SETUP` and excluded from method pass/fail counts per protocol.
    """
    if not scene_cfg:
        return True, "ok"

    # Guard against legacy typo key silently ignored by env.randomize()
    if "initial_stacks" in scene_cfg and "stacks" not in scene_cfg:
        return False, "INVALID_SCENE_SETUP: scene_cfg used deprecated key 'initial_stacks' instead of 'stacks'"

    fallen, fobj = any_cube_fallen(poses)
    if fallen:
        return False, f"INVALID_SCENE_SETUP: {fobj} started off table"

    # Verify required obstacle wall presence
    if scene_cfg.get("has_obstacle") and "obstacle_wall" not in poses:
        return False, "INVALID_SCENE_SETUP: has_obstacle=True but obstacle_wall missing"

    # Verify every requested initial stack physically formed
    stacks = scene_cfg.get("stacks") or []
    stacked_tops = set()
    for pair in stacks:
        if len(pair) != 2:
            return False, f"INVALID_SCENE_SETUP: malformed stack pair {pair!r}"
        top_c, bot_c = pair[0], pair[1]
        stacked_tops.add(top_c)
        if top_c not in poses or bot_c not in poses:
            return False, f"INVALID_SCENE_SETUP: missing {top_c} or {bot_c}"
        tp, to = _split_pose(poses[top_c])
        bp, _ = _split_pose(poses[bot_c])
        dz = tp[2] - bp[2]
        xy = math.hypot(tp[0] - bp[0], tp[1] - bp[1])
        tilt = quat_tilt_rad(to)
        if dz < min_stack_dz_m or xy > max_stack_xy_m or cube_face_tilt_rad(to) > 0.25:
            return (
                False,
                f"INVALID_SCENE_SETUP: expected initial stack ({top_c} on {bot_c}) failed "
                f"(dz={dz:.4f}m, xy={xy:.4f}m, tilt={tilt:.3f}rad)",
            )

    # Verify non-stacked cubes start resting flat on the table (not accidentally stacked/tipped)
    for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
        if c not in poses or c in stacked_tops:
            continue
        cp, co = _split_pose(poses[c])
        if abs(cp[2] - (TABLE_Z + CUBE_HALF)) > 0.015 or cube_face_tilt_rad(co) > 0.20:
            return (
                False,
                f"INVALID_SCENE_SETUP: base cube {c} not flat on table at init (z={cp[2]:.4f}m)",
            )

    return True, "ok"
