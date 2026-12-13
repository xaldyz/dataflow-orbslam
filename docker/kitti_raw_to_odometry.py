"""Convert a KITTI raw synced+rectified drive to the KITTI odometry layout used by mono_kitti.

Writes image_0/NNNNNN.png (left grayscale camera), times.txt (seconds from the first frame)
and gt_oxts.txt ("t x y z" per frame: GPS/IMU position in metres, local Mercator frame as in
the KITTI devkit), which docker/evaluate_ate.py uses as ground truth.
"""
import argparse
import datetime
import math
import os
import shutil


def parse_time(line):
    # e.g. "2011-09-30 12:40:21.358954960" (nanoseconds are truncated to microseconds)
    day, clock = line.strip().split(" ")
    hms, frac = clock.split(".")
    base = datetime.datetime.strptime(day + " " + hms, "%Y-%m-%d %H:%M:%S")
    return base.timestamp() + float("0." + frac)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("drive_dir")
    ap.add_argument("out_dir")
    ap.add_argument("--frames", type=int, default=0, help="keep the first N frames (0 = all)")
    args = ap.parse_args()

    with open(os.path.join(args.drive_dir, "image_00", "timestamps.txt")) as f:
        stamps = [parse_time(line) for line in f if line.strip()]
    n = len(stamps) if args.frames <= 0 else min(args.frames, len(stamps))
    img_out = os.path.join(args.out_dir, "image_0")
    os.makedirs(img_out, exist_ok=True)

    earth_radius = 6378137.0
    scale = None
    times, rows = [], []
    for i in range(n):
        shutil.copyfile(os.path.join(args.drive_dir, "image_00", "data", "%010d.png" % i),
                        os.path.join(img_out, "%06d.png" % i))
        t = stamps[i] - stamps[0]
        times.append(t)
        with open(os.path.join(args.drive_dir, "oxts", "data", "%010d.txt" % i)) as f:
            lat, lon, alt = (float(v) for v in f.read().split()[:3])
        if scale is None:
            scale = math.cos(lat * math.pi / 180.0)
        x = scale * lon * math.pi * earth_radius / 180.0
        y = scale * earth_radius * math.log(math.tan((90.0 + lat) * math.pi / 360.0))
        rows.append((t, x, y, alt))

    x0, y0, z0 = rows[0][1:]
    with open(os.path.join(args.out_dir, "times.txt"), "w") as f:
        f.writelines("%e\n" % t for t in times)
    with open(os.path.join(args.out_dir, "gt_oxts.txt"), "w") as f:
        f.writelines("%.6f %.4f %.4f %.4f\n" % (t, x - x0, y - y0, z - z0) for t, x, y, z in rows)
    print("wrote %d frames to %s" % (n, args.out_dir))


if __name__ == "__main__":
    main()
