#!/usr/bin/env bash
# Headless demo: run Dataflow ORB-SLAM2 mono_kitti on a KITTI sequence mounted at $DEMO_DATA
# (image_0/, times.txt, optional gt_oxts.txt), evaluate ATE, print "[demo] RESULT: PASS|FAIL".
set -uo pipefail
ROOT=/opt/dataflow-orbslam
DATA=${DEMO_DATA:-/data}
SETTINGS=${DEMO_SETTINGS:-$ROOT/Examples/Monocular/KITTI04-12.yaml}
ATE_MAX=${DEMO_ATE_MAX:-2.0}
MIN_TRACKED=${DEMO_MIN_TRACKED:-0.8}
OUT=${DEMO_OUT:-$(mktemp -d -t dfslam.XXXXXX)}
mkdir -p "$OUT"

fail() { echo "[demo] $*"; echo "[demo] RESULT: FAIL"; exit 1; }

[ -f "$DATA/times.txt" ] && [ -d "$DATA/image_0" ] || \
    fail "no sequence at $DATA (expected image_0/ and times.txt; see docker/fetch_kitti_raw.sh)"
command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,driver_version --format=csv,noheader \
    | sed 's/^/[demo] GPU: /'

ARGS=("$ROOT/Vocabulary/ORBvoc.txt" "$SETTINGS" "$DATA")
if [ -n "${DEMO_END_FRAME:-}" ]; then
    # fps multiplier, frames to skip, processing-time mode, realtime, init slowdown, start, end
    ARGS+=(1 0 "" "" 1 0 "$DEMO_END_FRAME")
fi
echo "[demo] output directory: $OUT"
cd "$OUT" || exit 1
start=$(date +%s)
xvfb-run -a -s "-screen 0 1280x1024x24" "$ROOT/build/mono_kitti" "${ARGS[@]}" 2>&1 | tee mono_kitti.log
rc=${PIPESTATUS[0]}
echo "[demo] mono_kitti exit code $rc after $(( $(date +%s) - start )) s"
[ "$rc" -eq 0 ] || fail "mono_kitti failed"
[ -s trajectory.tum ] || fail "no trajectory.tum written"

n_frames=$(grep -c . "$DATA/times.txt")
[ -n "${DEMO_END_FRAME:-}" ] && [ "$DEMO_END_FRAME" -lt "$n_frames" ] && n_frames=$DEMO_END_FRAME
# times.txt written by mono_kitti: nframe init lost timestamp time kf kf_requested elaborated
tracked=$(awk 'NR>1 && $2==1 && $3==0 && $8==1' times.txt | wc -l)
n_kf=$(grep -c . kf_trajectory.tum)
echo "[demo] frames: $n_frames, tracked (initialised, not lost): $tracked, keyframes: $n_kf"
grep -E "median tracking time|mean tracking time" mono_kitti.log | sed 's/^/[demo] /'

ok=$(python3 -c "print(int($tracked >= $MIN_TRACKED * $n_frames))")
[ "$ok" -eq 1 ] || fail "only $tracked of $n_frames frames tracked (< $MIN_TRACKED)"

if [ -f "$DATA/gt_oxts.txt" ]; then
    python3 -I "$ROOT/docker/evaluate_ate.py" trajectory.tum "$DATA/gt_oxts.txt" | tee ate.txt
    ate=$(sed -n 's/.*ATE_RMSE=\([0-9.]*\).*/\1/p' ate.txt)
    [ -n "$ate" ] || fail "ATE evaluation failed"
    ok=$(python3 -c "print(int($ate <= $ATE_MAX))")
    [ "$ok" -eq 1 ] || fail "ATE RMSE $ate m > $ATE_MAX m"
fi
echo "[demo] RESULT: PASS"
