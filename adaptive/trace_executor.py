"""Hardware-mapped observable trace executor wrapping CaP + RobotSkills + VisionLocator.

Observable runtime signals ONLY (exact physical-robot analogs, zero privileged ground truth):
  1. Multi-view RGB-D perceived object centers (VisionLocator.locate_all_detailed())
  2. 6-axis wrist force-torque sensor at panda_hand_joint (joint 8): horizontal transit
     reaction force F_xy > 45.0 N while z_ee > 0.50 m and carrying -> contact_alert
  3. Observable gripper finger width (joints 9+10) + grasp return status
  4. Timestamped step sequence & AST/runtime errors
"""
import ast
import math
import time
import pybullet as p

from adaptive.temporal_trace import ExecutionTrace, TraceStep


class ObservableTraceExecutor:
    WRIST_JOINT_IDX = 8
    TRANSIT_FT_THRESHOLD_N = 45.0

    def __init__(self, skills, cap, vision_locator, physics_client_id: int = 0):
        self.skills = skills
        self.cap = cap
        self.loc = vision_locator
        self.client = physics_client_id
        if p.isConnected(self.client):
            p.enableJointForceTorqueSensor(self.skills.robot_id, self.WRIST_JOINT_IDX, True, physicsClientId=self.client)

    def _perceived_positions(self) -> dict[str, list[float]]:
        self.loc.clear_cache()
        details = self.loc.locate_all_detailed()
        return {name: list(info["position"]) for name, info in details.items() if "position" in info}

    def _gripper_width_m(self) -> float:
        if not p.isConnected(self.client):
            return 0.0
        l = p.getJointState(self.skills.robot_id, 9, physicsClientId=self.client)[0]
        r = p.getJointState(self.skills.robot_id, 10, physicsClientId=self.client)[0]
        return round(float(l + r), 4)

    def execute_traced(
        self,
        plan: str | None,
        task_id: str,
        command: str,
        capture_post_release_perception: bool = True,
    ) -> tuple[bool, ExecutionTrace]:
        """Executes an AST-safe plan step-by-step and returns (exec_ok, observable ExecutionTrace)."""
        trace = ExecutionTrace(task_id=task_id, command=command)
        trace.initial_perceived = self._perceived_positions()

        if not plan or not plan.strip():
            trace.runtime_error = "Empty or refused plan"
            trace.runtime_failure_code = "F_EXEC_SYNTAX"
            trace.final_perceived = dict(trace.initial_perceived)
            trace.t_end = time.time()
            return False, trace

        lines = self.cap._clean_plan(plan)
        if not lines or not self.cap._validate_ast("\n".join(lines)):
            trace.runtime_error = self.cap.last_error or "AST validation failed"
            trace.runtime_failure_code = self.cap.last_failure_code or "F_EXEC_SYNTAX"
            trace.final_perceived = dict(trace.initial_perceived)
            trace.t_end = time.time()
            return False, trace

        # Monitor observable wrist F/T sensor during every simulation tick of each step
        step_ft = {"max_fxy": 0.0, "spike_steps": 0}
        orig_step = p.stepSimulation

        def ft_hooked_step(*args, **kwargs):
            res = orig_step(*args, **kwargs)
            if p.isConnected(self.client):
                ee = p.getLinkState(self.skills.robot_id, self.skills.ee_link, physicsClientId=self.client)[0]
                if ee[2] > 0.50 and self.skills.grasped_object is not None:
                    ft = p.getJointState(self.skills.robot_id, self.WRIST_JOINT_IDX, physicsClientId=self.client)[2]
                    fxy = math.hypot(ft[0], ft[1])
                    if fxy > step_ft["max_fxy"]:
                        step_ft["max_fxy"] = fxy
                    if fxy > self.TRANSIT_FT_THRESHOLD_N:
                        step_ft["spike_steps"] += 1
            return res

        scope = dict(self.cap.sandbox)
        exec_ok = True
        p.stepSimulation = ft_hooked_step
        try:
            for idx, line in enumerate(lines):
                step_ft["max_fxy"] = 0.0
                step_ft["spike_steps"] = 0
                t0 = time.time()
                stmt = ast.parse(line, mode="exec").body[0]
                prim, call_args = self._parse_step_meta(stmt, scope)
                grasp_ok = None
                step_err = None
                try:
                    if prim == "grasp" and isinstance(stmt, ast.Expr):
                        grasp_ok = bool(eval(compile(ast.Expression(stmt.value), "<trace>", "eval"), {"__builtins__": {}}, scope))
                        if grasp_ok is False:
                            step_err = f"Grasp failed at step {idx}: {line}"
                            trace.runtime_error = step_err
                            trace.runtime_failure_code = "F_COLLISION"
                            exec_ok = False
                    else:
                        exec(compile(ast.Module(body=[stmt], type_ignores=[]), "<trace>", "exec"), {"__builtins__": {}}, scope)
                        if prim == "grasp" and isinstance(stmt, ast.Assign):
                            # Check observable gripper width even if assigned (ok = grasp(...))
                            target_var = stmt.targets[0].id if isinstance(stmt.targets[0], ast.Name) else None
                            if target_var and scope.get(target_var) is False:
                                grasp_ok = False
                                step_err = f"Assigned grasp failed at step {idx}: {line}"
                                trace.runtime_error = step_err
                                trace.runtime_failure_code = "F_COLLISION"
                                exec_ok = False

                    if prim == "release" and p.isConnected(self.client):
                        for _ in range(90):
                            p.stepSimulation(physicsClientId=self.client)
                except Exception as exc:
                    step_err = f"{type(exc).__name__}: {exc}"
                    trace.runtime_error = step_err
                    trace.runtime_failure_code = "F_RUNTIME"
                    exec_ok = False

                perc_after = self._perceived_positions() if (prim == "release" and capture_post_release_perception) else {}
                alert = step_ft["spike_steps"] >= 2
                ev = f"wrist_FT_xy_peak={step_ft['max_fxy']:.1f}N ({step_ft['spike_steps']} ticks > {self.TRANSIT_FT_THRESHOLD_N:.0f}N)" if alert else ""
                trace.steps.append(
                    TraceStep(
                        step_idx=idx,
                        statement=line,
                        primitive=prim,
                        args=call_args,
                        t_start=t0,
                        t_end=time.time(),
                        grasp_ok=grasp_ok,
                        gripper_width_m=self._gripper_width_m(),
                        ee_pose_after=self.skills.get_ee_pos() if p.isConnected(self.client) else None,
                        contact_alert=alert,
                        contact_evidence=ev,
                        perceived_after=perc_after,
                        error=step_err,
                    )
                )
                if not exec_ok:
                    break
        finally:
            p.stepSimulation = orig_step

        self.skills.home()
        trace.final_perceived = self._perceived_positions()
        trace.t_end = time.time()
        return exec_ok, trace

    @staticmethod
    def _parse_step_meta(stmt, scope: dict) -> tuple[str, list]:
        call = None
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Call):
            call = stmt.value
        elif isinstance(stmt, ast.Assign) and isinstance(stmt.value, ast.Call):
            call = stmt.value
        if call is None or not isinstance(call.func, ast.Name):
            return "assign", []
        prim = call.func.id
        args = []
        for a in call.args:
            if isinstance(a, ast.Constant):
                args.append(a.value)
            elif isinstance(a, ast.Name) and a.id in scope:
                args.append(scope[a.id])
            else:
                args.append(ast.unparse(a) if hasattr(ast, "unparse") else str(type(a).__name__))
        return prim, args
