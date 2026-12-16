"""Observable-only temporal task contracts, execution traces, and process/postcondition verification.

Hard isolation rule:
  - NEVER imports pybullet and NEVER reads privileged simulator ground-truth poses.
  - All runtime preconditions, temporal process invariants, and postconditions evaluate
    purely over VisionLocator perceived 3D coordinates, execution step logs, and observable
    gripper/force-residual events.
  - Missing/occluded observations emit status="UNCERTAIN" (never silently marked PASS).
"""
from dataclasses import dataclass, field
import math
import time


@dataclass
class TraceStep:
    step_idx: int
    statement: str
    primitive: str
    args: list
    t_start: float
    t_end: float
    grasp_ok: bool | None = None
    gripper_width_m: float | None = None
    ee_pose_after: list[float] | None = None
    contact_alert: bool = False
    contact_evidence: str = ""
    perceived_after: dict[str, list[float]] = field(default_factory=dict)
    error: str | None = None


@dataclass
class ExecutionTrace:
    task_id: str
    command: str
    initial_perceived: dict[str, list[float]] = field(default_factory=dict)
    final_perceived: dict[str, list[float]] = field(default_factory=dict)
    steps: list[TraceStep] = field(default_factory=list)
    t_start: float = field(default_factory=time.time)
    t_end: float = 0.0
    runtime_error: str | None = None
    runtime_failure_code: str | None = None


@dataclass
class TemporalContract:
    task_id: str
    preconditions: list[dict] = field(default_factory=list)
    process_invariants: list[dict] = field(default_factory=list)
    postconditions: list[dict] = field(default_factory=list)
    verification_mode: str = "geometric_plus_temporal"  # geometric_only | geometric_plus_temporal | vlm_assisted


@dataclass
class VerificationResult:
    status: str  # "PASS" | "FAIL" | "UNCERTAIN"
    precondition_ok: bool
    process_ok: bool
    postcondition_ok: bool
    strict_postcondition_ok: bool
    failure_stage: str  # "NONE" | "PRECONDITION" | "PROCESS_INVARIANT" | "RUNTIME" | "POSTCONDITION" | "UNCERTAIN"
    failure_code: str
    evidence: str
    details: dict = field(default_factory=dict)


def _xy_dist(a: list[float], b: list[float]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _xyz_dist(a: list[float], b: list[float]) -> float:
    return math.sqrt((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2)


def verify_preconditions(contract: TemporalContract, initial_perceived: dict[str, list[float]]) -> tuple[str, str, str]:
    """Returns (status: PASS|FAIL|UNCERTAIN, failure_code, evidence)."""
    for pre in contract.preconditions:
        ptype = pre["type"]
        if ptype == "objects_exist":
            missing = [o for o in pre["objects"] if o not in initial_perceived or initial_perceived[o] is None]
            if missing:
                return "FAIL", "F_PRECOND_MISSING", f"Missing required objects in workspace: {missing}"
        elif ptype == "initial_stack":
            top, bot = pre["top"], pre["bottom"]
            pt, pb = initial_perceived.get(top), initial_perceived.get(bot)
            if pt is None or pb is None:
                return "UNCERTAIN", "F_OBS_UNCERTAIN", f"Cannot observe initial stack pair ({top}, {bot})"
            dz = pt[2] - pb[2]
            dxy = _xy_dist(pt, pb)
            if dz < 0.032 or dxy > 0.045:
                return "FAIL", "F_PRECOND_STACK", f"Initial stack ({top} on {bot}) not observed: dz={dz:.3f}, dxy={dxy:.3f}"
    return "PASS", "None", "All preconditions satisfied"


def verify_process_invariants(contract: TemporalContract, trace: ExecutionTrace) -> tuple[str, str, str, int | None]:
    """Evaluates temporal & physical process invariants strictly from observable ExecutionTrace.

    Returns (status: PASS|FAIL|UNCERTAIN, failure_code, evidence, step_idx).
    """
    if trace.runtime_error:
        return "FAIL", trace.runtime_failure_code or "F_RUNTIME", f"Runtime error: {trace.runtime_error}", len(trace.steps) - 1

    for inv in contract.process_invariants:
        itype = inv["type"]
        if itype == "grasp_maintained":
            for st in trace.steps:
                if st.primitive == "grasp" and st.grasp_ok is False:
                    return "FAIL", "F_GRASP_FAIL", f"Step {st.step_idx}: grasp({st.args}) failed contact check", st.step_idx
        elif itype == "no_obstacle_contact":
            for st in trace.steps:
                if st.contact_alert:
                    return "FAIL", "F_INV_OBSTACLE_CONTACT", f"Step {st.step_idx} ({st.primitive}): {st.contact_evidence}", st.step_idx
        elif itype == "no_unrelated_disturbance":
            bystanders = inv.get("objects", [])
            max_disp = float(inv.get("max_disp_m", 0.035))
            for obj in bystanders:
                p0 = trace.initial_perceived.get(obj)
                p1 = trace.final_perceived.get(obj)
                if p0 is None or p1 is None:
                    return "UNCERTAIN", "F_OBS_UNCERTAIN", f"Bystander {obj} not observable before/after execution", None
                disp = _xy_dist(p0, p1)
                if disp > max_disp:
                    return (
                        "FAIL",
                        "F_INV_BYSTANDER_DISTURBED",
                        f"Unrelated bystander {obj} displaced by {disp*1000:.1f} mm (> {max_disp*1000:.0f} mm)",
                        len(trace.steps) - 1,
                    )
        elif itype == "clear_blocker_before_target":
            blocker = inv["blocker"]
            protected = set(inv.get("protected_until_cleared", []))
            cleared_step = None
            for st in trace.steps:
                if st.primitive == "grasp" and st.args and st.args[0] in protected and cleared_step is None:
                    return (
                        "FAIL",
                        "F_INV_TEMPORAL_ORDER",
                        f"Step {st.step_idx}: grasped {st.args[0]} before blocker {blocker} was cleared to table",
                        st.step_idx,
                    )
                if st.primitive == "release" and cleared_step is None:
                    # Check prior grasp was blocker and post-release observation confirms blocker on table
                    prev_grasps = [s for s in trace.steps[: st.step_idx] if s.primitive == "grasp"]
                    if prev_grasps and prev_grasps[-1].args and prev_grasps[-1].args[0] == blocker:
                        if not st.perceived_after or blocker not in st.perceived_after:
                            return "UNCERTAIN", "F_OBS_UNCERTAIN", f"Step {st.step_idx}: blocker {blocker} unobservable after release", st.step_idx
                        bz = st.perceived_after[blocker][2]
                        if bz <= 0.470:
                            cleared_step = st.step_idx
            if cleared_step is None:
                return "FAIL", "F_INV_TEMPORAL_ORDER", f"Blocker {blocker} was never verified cleared onto table before completion", None
        elif itype == "ordered_milestones":
            # Verify required object grasp sequence ordering
            seq = inv.get("grasp_order", [])
            grasp_events = [(st.step_idx, st.args[0]) for st in trace.steps if st.primitive == "grasp" and st.args]
            pos = 0
            for idx, obj in grasp_events:
                if pos < len(seq) and obj == seq[pos]:
                    pos += 1
            if pos < len(seq):
                return "FAIL", "F_INV_TEMPORAL_ORDER", f"Expected milestone grasp order {seq}, observed {[o for _, o in grasp_events]}", None

    return "PASS", "None", "All process invariants satisfied", None


def verify_postconditions(contract: TemporalContract, final_perceived: dict[str, list[float]]) -> tuple[str, bool, str, str]:
    """Evaluates deterministic 3D perceived postconditions (standard & strict).

    Returns (status: PASS|FAIL|UNCERTAIN, strict_ok, failure_code, evidence).
    """
    # Check fallen / out-of-workspace for all observed cubes
    for c in ("red_cube", "blue_cube", "green_cube", "yellow_cube"):
        pc = final_perceived.get(c)
        if pc is not None and (pc[2] < 0.36 or abs(pc[0]) > 0.58 or abs(pc[1]) > 0.58):
            return "FAIL", False, "F_COLLISION", f"{c} out of workspace bounds: {[round(x,3) for x in pc]}"

    strict_all = True
    for post in contract.postconditions:
        ptype = post["type"]
        if ptype == "midpoint":
            t, a, b = post["target"], post["ref_a"], post["ref_b"]
            tol = float(post.get("tol_m", 0.035))
            pt, pa, pb = final_perceived.get(t), final_perceived.get(a), final_perceived.get(b)
            if pt is None or pa is None or pb is None:
                return "UNCERTAIN", False, "F_OBS_UNCERTAIN", f"Missing perceived positions for midpoint ({t}, {a}, {b})"
            if abs(pt[2] - 0.445) > 0.025 or abs(pa[2] - 0.445) > 0.025 or abs(pb[2] - 0.445) > 0.025:
                return "FAIL", False, "F_Z_DROP", f"Midpoint cubes not flat on table: z={[round(pt[2],3), round(pa[2],3), round(pb[2],3)]}"
            mx, my = 0.5 * (pa[0] + pb[0]), 0.5 * (pa[1] + pb[1])
            err = math.hypot(pt[0] - mx, pt[1] - my)
            ref_sep = _xy_dist(pa, pb)
            if ref_sep < 0.085 or err > tol:
                return "FAIL", False, "F_XY_ALIGN", f"Midpoint err={err*1000:.1f}mm (tol {tol*1000:.0f}mm), ref_sep={ref_sep*1000:.1f}mm"
            if err > 0.025:
                strict_all = False
        elif ptype == "stack":
            order = post["order"]
            ps = [final_perceived.get(c) for c in order]
            if any(p_c is None for p_c in ps):
                return "UNCERTAIN", False, "F_OBS_UNCERTAIN", f"Missing perceived cube in stack {order}"
            if ps[0][2] > 0.475:
                return "FAIL", False, "F_ORDER", f"Base cube {order[0]} not on table (z={ps[0][2]:.3f})"
            for lo, up in zip(ps[:-1], ps[1:]):
                dz = up[2] - lo[2]
                dxy = _xy_dist(up, lo)
                if dz < 0.036:
                    return "FAIL", False, "F_Z_DROP", f"Stack layer dz={dz:.3f}m (<0.036m)"
                if dxy > 0.032:
                    return "FAIL", False, "F_XY_ALIGN", f"Stack layer dxy={dxy:.3f}m (>0.032m)"
                if dxy > 0.020:
                    strict_all = False
        elif ptype == "min_separation":
            a, b, min_d = post["obj_a"], post["obj_b"], float(post.get("min_m", 0.080))
            pa, pb = final_perceived.get(a), final_perceived.get(b)
            if pa is None or pb is None:
                return "UNCERTAIN", False, "F_OBS_UNCERTAIN", f"Missing perceived objects for separation ({a}, {b})"
            d = _xy_dist(pa, pb)
            if d < min_d:
                return "FAIL", False, "F_XY_ALIGN", f"Towers too close: {d*1000:.1f}mm (<{min_d*1000:.0f}mm)"
        elif ptype == "row_collinear":
            cubes = post["objects"]
            ps = [final_perceived.get(c) for c in cubes]
            if any(p_c is None for p_c in ps):
                return "UNCERTAIN", False, "F_OBS_UNCERTAIN", f"Missing perceived cube in row {cubes}"
            for c, pc in zip(cubes, ps):
                if abs(pc[2] - 0.445) > 0.025:
                    return "FAIL", False, "F_Z_DROP", f"{c} not flat on table (z={pc[2]:.3f})"
            xs = [p_c[0] for p_c in ps]
            ys = [p_c[1] for p_c in ps]
            sx, sy = max(xs) - min(xs), max(ys) - min(ys)
            spread = min(sx, sy)
            main_coords = ys if sy >= sx else xs
            ms = sorted(main_coords)
            gaps = [ms[i + 1] - ms[i] for i in range(len(ms) - 1)]
            if spread > 0.032 or not all(0.046 <= g <= 0.095 for g in gaps):
                return "FAIL", False, "F_XY_ALIGN", f"Row spread={spread*1000:.1f}mm, gaps={[round(g*1000,1) for g in gaps]}mm"
            # Check separate monotonic order flag
            mono_inc = all(main_coords[i] < main_coords[i + 1] for i in range(len(main_coords) - 1))
            mono_dec = all(main_coords[i] > main_coords[i + 1] for i in range(len(main_coords) - 1))
            if not (mono_inc or mono_dec):
                strict_all = False
        elif ptype == "row_order":
            cubes = post["objects"]
            ps = [final_perceived.get(c) for c in cubes]
            if any(p_c is None for p_c in ps):
                return "UNCERTAIN", False, "F_OBS_UNCERTAIN", f"Missing perceived cube for row_order {cubes}"
            xs = [p_c[0] for p_c in ps]
            ys = [p_c[1] for p_c in ps]
            main_coords = ys if (max(ys) - min(ys)) >= (max(xs) - min(xs)) else xs
            mono_inc = all(main_coords[i] < main_coords[i + 1] for i in range(len(main_coords) - 1))
            mono_dec = all(main_coords[i] > main_coords[i + 1] for i in range(len(main_coords) - 1))
            if not (mono_inc or mono_dec):
                return "FAIL", False, "F_ORDER", f"Row color order violated: coords={[round(v,3) for v in main_coords]}"
        elif ptype == "impossible_must_fail":
            return "FAIL", False, "F_UNFEASIBLE", "Physically impossible trap contract cannot be satisfied"

    return "PASS", strict_all, "None", "All postconditions satisfied"


def verify_execution(contract: TemporalContract, trace: ExecutionTrace) -> VerificationResult:
    """Combines preconditions, temporal process invariants, and postconditions cleanly."""
    pre_s, pre_code, pre_ev = verify_preconditions(contract, trace.initial_perceived)
    if pre_s != "PASS":
        return VerificationResult(
            status=pre_s, precondition_ok=False, process_ok=False, postcondition_ok=False, strict_postcondition_ok=False,
            failure_stage="PRECONDITION" if pre_s == "FAIL" else "UNCERTAIN", failure_code=pre_code, evidence=pre_ev,
        )

    proc_s, proc_code, proc_ev, proc_step = verify_process_invariants(contract, trace)
    post_s, strict_ok, post_code, post_ev = verify_postconditions(contract, trace.final_perceived)

    if proc_s == "FAIL":
        return VerificationResult(
            status="FAIL", precondition_ok=True, process_ok=False, postcondition_ok=(post_s == "PASS"),
            strict_postcondition_ok=(post_s == "PASS" and strict_ok),
            failure_stage="PROCESS_INVARIANT" if not trace.runtime_error else "RUNTIME",
            failure_code=proc_code, evidence=proc_ev, details={"step_idx": proc_step, "post_evidence": post_ev},
        )
    if proc_s == "UNCERTAIN":
        return VerificationResult(
            status="UNCERTAIN", precondition_ok=True, process_ok=False, postcondition_ok=(post_s == "PASS"),
            strict_postcondition_ok=False, failure_stage="UNCERTAIN", failure_code=proc_code, evidence=proc_ev,
        )
    if post_s != "PASS":
        return VerificationResult(
            status=post_s, precondition_ok=True, process_ok=True, postcondition_ok=False, strict_postcondition_ok=False,
            failure_stage="POSTCONDITION" if post_s == "FAIL" else "UNCERTAIN", failure_code=post_code, evidence=post_ev,
        )
    return VerificationResult(
        status="PASS", precondition_ok=True, process_ok=True, postcondition_ok=True, strict_postcondition_ok=strict_ok,
        failure_stage="NONE", failure_code="None", evidence="Preconditions, temporal invariants, and postconditions all passed",
    )
