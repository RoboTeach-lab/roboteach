"""Reviewer 2 M6: localisation error per object type (single overhead camera vs four cameras), no API calls.

Same scene generator and seeds as run_perception_benchmark in benchmark/runner.py (all objects visible).
"""
import json
import math
import os
import sys

import numpy as np
import pybullet as p

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from simulation.env import RoboTeachEnv  # noqa: E402
from simulation.camera import SimCamera  # noqa: E402
from perception.vision_locator import VisionLocator  # noqa: E402
from benchmark.ablation_suite import naive_single_view_locate  # noqa: E402

N = int(os.getenv("N_SCENES", "30"))
NAMES = ["red_cube", "blue_cube", "green_cube", "yellow_cube", "brown_box", "obstacle_wall"]


def rmse(v):
    return round(float(math.sqrt(np.mean(np.square(v)))), 2) if v else None


def main():
    env = RoboTeachEnv(headless=True, seed=100, include_container=True, include_obstacle=True)
    cam = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(cam, env.object_dimensions)
    err = {k: {"single": [], "four": [], "single_xy": [], "single_z": [], "four_xy": [], "four_z": []} for k in ("cube", "brown_box", "obstacle_wall")}
    try:
        for i in range(0, 2 * N, 2):
            env.reset()
            env.randomize({"stacks": [], "has_obstacle": True}, seed=1000 + i)
            loc.clear_cache()
            top = cam.capture_rgbd("top")
            det = loc.locate_all_detailed()
            for name in NAMES:
                gt, _ = p.getBasePositionAndOrientation(env.objects[name], physicsClientId=env.client)
                key = "cube" if name.endswith("_cube") else name
                s = naive_single_view_locate(cam, loc, name, frame=top)
                f = det.get(name, {}).get("position")
                for tag, est in (("single", s), ("four", f)):
                    if est is None:
                        continue
                    d = np.asarray(est) - np.asarray(gt)
                    err[key][tag].append(float(np.linalg.norm(d)) * 1000)
                    err[key][tag + "_xy"].append(float(np.linalg.norm(d[:2])) * 1000)
                    err[key][tag + "_z"].append(float(abs(d[2])) * 1000)
    finally:
        env.close()
    out = {k: {m: rmse(v) for m, v in d.items()} | {"n": len(d["four"])} for k, d in err.items()}
    out["note"] = ("RMSE in mm, all objects visible. Box and wall are tall objects: the overhead camera sees their top edges, "
                   "so a single-view estimate places them too high and off-centre.")
    os.makedirs(os.path.join(ROOT, "benchmark", "results", "revision"), exist_ok=True)
    with open(os.path.join(ROOT, "benchmark", "results", "revision", "perception_breakdown.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
