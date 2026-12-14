#!/usr/bin/env bash
# Download KITTI raw drive 2011_09_30_drive_0016 (synced+rectified, 1.1 GB; this is KITTI
# odometry sequence 04, frames 0-270) and convert it to the layout mono_kitti expects:
#   <out>/seq04/image_0/000000.png ... , <out>/seq04/times.txt, <out>/seq04/gt_oxts.txt
# Usage: docker/fetch_kitti_raw.sh <out_dir> [path/to/2011_09_30_drive_0016_sync.zip]
# The KITTI dataset is released under CC BY-NC-SA 3.0; see https://www.cvlibs.net/datasets/kitti/
set -euo pipefail
OUT=${1:?usage: $0 <out_dir> [zip]}
ZIP=${2:-$OUT/2011_09_30_drive_0016_sync.zip}
URL=https://s3.eu-central-1.amazonaws.com/avg-kitti/raw_data/2011_09_30_drive_0016/2011_09_30_drive_0016_sync.zip
HERE=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$OUT"
if [ ! -f "$ZIP" ]; then
    wget -c -O "$ZIP" "$URL"
fi
RAW="$OUT/raw"
mkdir -p "$RAW"
unzip -q -o "$ZIP" '2011_09_30/2011_09_30_drive_0016_sync/image_00/*' \
    '2011_09_30/2011_09_30_drive_0016_sync/oxts/*' -d "$RAW"
python3 -I "$HERE/kitti_raw_to_odometry.py" \
    "$RAW/2011_09_30/2011_09_30_drive_0016_sync" "$OUT/seq04" --frames 271
