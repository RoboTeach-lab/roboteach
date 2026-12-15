"""Empirical basis of the 0.82 coefficient in the side-camera centre estimate (Eq. 2), no API calls.

For a cube hidden under another cube, each side camera sees part of its faces. Eq. 2 moves the median of the
visible points away from the camera by k * r (r = half width). For every side view and scene this script
computes the k that would place the estimate exactly at the true centre (projection of the true offset on the
viewing direction) and reports its distribution, plus the RMSE of the fused estimate for several k values.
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

N_SCENES = int(os.getenv("N_SCENES", "60"))
KS = [0.0, 0.5, 0.7, 0.82, 0.9, 1.0, 1.2, 1.414]


def main():
    env = RoboTeachEnv(headless=True, seed=100, include_container=True, include_obstacle=False)
    cam = SimCamera(headless=True, physics_client_id=env.client)
    loc = VisionLocator(cam, env.object_dimensions)
    r = 0.025
    k_star, lateral, fused_err = [], [], {k: [] for k in KS}
    views = ["front_isometric", "side_isometric", "opposite_isometric"]
    try:
        for i in range(N_SCENES):
            env.reset()
            env.randomize({"stacks": [["red_cube", "blue_cube"], ["green_cube", "red_cube"]], "has_obstacle": False}, seed=2000 + 2 * i + 1)
            for cube in ("blue_cube", "red_cube"):
                gt, _ = p.getBasePositionAndOrientation(env.objects[cube], physicsClientId=env.client)
                gt = np.asarray(gt)
                per_view = []
                for v in views:
                    pts = loc._extract_view_cloud(v, cube, frame=cam.capture_rgbd(v))
                    if pts is None:
                        continue
                    med = np.median(pts, axis=0)
                    eye = np.asarray(cam.VIEWS[v]["eye"], dtype=float)
                    u = med[:2] - eye[:2]
                    u = u / (np.linalg.norm(u) + 1e-12)
                    off = gt[:2] - med[:2]
                    k_star.append(float(off @ u) / r)
                    lateral.append(float(abs(off[0] * u[1] - off[1] * u[0])) * 1000.0)
                    per_view.append((med[:2], u))
                if not per_view:
                    continue
                for k in KS:
                    est = np.median(np.asarray([m + u * k * r for m, u in per_view]), axis=0)
                    fused_err[k].append(float(np.linalg.norm(est - gt[:2])) * 1000.0)
    finally:
        env.close()
    ks = np.asarray(k_star)
    out = {
        "n_view_estimates": int(len(ks)),
        "k_star_mean": round(float(ks.mean()), 3),
        "k_star_median": round(float(np.median(ks)), 3),
        "k_star_iqr": [round(float(np.percentile(ks, 25)), 3), round(float(np.percentile(ks, 75)), 3)],
        "lateral_error_mm_median": round(float(np.median(lateral)), 2),
        "xy_rmse_mm_by_k": {str(k): round(float(math.sqrt(np.mean(np.square(e)))), 2) for k, e in fused_err.items() if e},
    }
    os.makedirs(os.path.join(ROOT, "benchmark", "results", "revision"), exist_ok=True)
    with open(os.path.join(ROOT, "benchmark", "results", "revision", "ray_coefficient_study.json"), "w") as fh:
        json.dump(out, fh, indent=2)
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
