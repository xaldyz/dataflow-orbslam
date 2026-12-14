"""Absolute trajectory error of a monocular ORB-SLAM2 TUM trajectory against KITTI OXTS positions.

Usage: python3 evaluate_ate.py <trajectory.tum> <gt_oxts.txt> [--max-dt 0.02]
The estimate is aligned to the ground truth with a similarity transform (Umeyama, scale
included, as monocular SLAM has no metric scale). Prints matched poses, scale, RMSE.
"""
import argparse
import sys

import numpy as np


def load(path, cols):
    rows = []
    with open(path) as f:
        for line in f:
            parts = line.split()
            if len(parts) >= cols and not line.startswith("#"):
                rows.append([float(v) for v in parts[:cols]])
    return np.array(rows).reshape(-1, cols)


def umeyama(src, dst):
    mu_s, mu_d = src.mean(0), dst.mean(0)
    xs, xd = src - mu_s, dst - mu_d
    cov = xd.T @ xs / len(src)
    u, d, vt = np.linalg.svd(cov)
    s = np.eye(3)
    if np.linalg.det(u) * np.linalg.det(vt) < 0:
        s[2, 2] = -1
    rot = u @ s @ vt
    var_s = (xs ** 2).sum() / len(src)
    scale = np.trace(np.diag(d) @ s) / var_s
    trans = mu_d - scale * rot @ mu_s
    return scale, rot, trans


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("estimate")
    ap.add_argument("groundtruth")
    ap.add_argument("--max-dt", type=float, default=0.02)
    args = ap.parse_args()

    est = load(args.estimate, 4)
    gt = load(args.groundtruth, 4)
    pairs = []
    for row in est:
        k = int(np.argmin(np.abs(gt[:, 0] - row[0])))
        if abs(gt[k, 0] - row[0]) <= args.max_dt:
            pairs.append((row[1:4], gt[k, 1:4]))
    if len(pairs) < 3:
        print("[eval] matched poses: %d (too few)" % len(pairs))
        return 1
    src = np.array([p[0] for p in pairs])
    dst = np.array([p[1] for p in pairs])
    scale, rot, trans = umeyama(src, dst)
    err = np.linalg.norm((scale * (rot @ src.T)).T + trans - dst, axis=1)
    length = np.linalg.norm(np.diff(dst, axis=0), axis=1).sum()
    print("[eval] matched poses: %d of %d ground-truth frames" % (len(pairs), len(gt)))
    print("[eval] trajectory length (gt): %.1f m, sim3 scale: %.3f" % (length, scale))
    print("[eval] ATE RMSE: %.3f m, mean: %.3f m, max: %.3f m"
          % (np.sqrt((err ** 2).mean()), err.mean(), err.max()))
    print("[eval] ATE_RMSE=%.4f MATCHED=%d GT=%d" % (np.sqrt((err ** 2).mean()), len(pairs), len(gt)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
