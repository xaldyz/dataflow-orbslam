---
venue: IROS
year: 2019
repo: xaldyz__dataflow-orbslam
url: https://github.com/xaldyz/dataflow-orbslam
commit: dbc344b
paper: Data Flow ORB-SLAM for Real-time Performance on Embedded GPU Boards
languages: C++, CUDA
ros: none
upstream_docker: Dockerfile broken (parse error from a missing line continuation; CUDA 10.2 base image removed from Docker Hub)
replication_files: docker/Dockerfile.demo, docker/Dockerfile.demo.dockerignore, docker/run_demo.sh, docker/fetch_kitti_raw.sh, docker/kitti_raw_to_odometry.py, docker/evaluate_ate.py
base_image: nvidia/cuda:11.1.1-devel-ubuntu18.04
gpu_required: "yes"
data: downloaded KITTI raw 2011_09_30_drive_0016 synced (= odometry seq 04, 271 frames), 1.1 GB zip
demo: mono_kitti with the GPU data-flow ORB extraction on KITTI seq 04 (Xvfb viewer), Sim(3) ATE against OXTS GPS
run_command: docker build -f docker/Dockerfile.demo --build-arg JOBS=3 --build-arg CUDA_ARCH_BIN=8.6 -t osrr/xaldyz__dataflow-orbslam:demo . && docker run --rm --gpus all --cpus=3 -v <data>/seq04:/data:ro osrr/xaldyz__dataflow-orbslam:demo
result: partial
result_detail: "KITTI seq 04 on RTX 3090: 270/271 frames tracked, 150 keyframes, ATE RMSE 0.31 m over 392 m (Sim3); median tracking 14.2 ms vs 21.6 ms for the standard ORB-SLAM2 build; Jetson TX2 real-time results of the paper not checked"
fixes: new Dockerfile on CUDA 11.1 (10.2 image gone); OpenCV 3.4.16 instead of 3.4.3 (CUDA 11); BUILD_LIST must include photo/video/objdetect/ml for opencv/cv.h; CMake 3.10 syntax (-H/-B, -- -jN); Pangolin v0.6; Xvfb for the always-on viewer; raw-to-odometry converter and OXTS ATE evaluator
image_size: 5.78 GB
build_minutes: 22
work_minutes: 95
date: "2026-12-13"
---

## Summary

Dataflow ORB-SLAM2 (Aldegheri, Bombieri, Bloisi, Farinelli, IROS 2019) is an ORB-SLAM2 fork in which ORB feature extraction is written as a data-flow graph, with its heavy nodes (pyramid scaling, Gaussian blur, FAST) running as CUDA kernels. The paper targets real time on a Jetson TX2. The upstream Dockerfile no longer builds, so I wrote a new image, `docker/Dockerfile.demo`. It uses CUDA 11.1, OpenCV 3.4.16 with the CUDA contrib modules, and Pangolin v0.6, and builds `mono_kitti` with the GPU data-flow extraction.

The demo runs on KITTI odometry sequence 04. This is the same drive as raw sequence 2011_09_30_drive_0016, which is used because the full odometry set is 22 GB. On an RTX 3090, 270 of 271 frames were tracked. After Sim(3) alignment to the OXTS GPS positions, the ATE RMSE was 0.31 m over 392 m. Median tracking time was 14.2 ms, compared with 21.6 ms for the standard ORB-SLAM2 configuration built from the same repository. The result is **partial**: the paper's claims concern real-time frame rates on a Jetson TX2, and these could not be checked on this desktop host.

## Repository

- `src/`, `include/`: ORB-SLAM2, with `#ifdef CUSTOM_VX` / `CUSTOM_VX_GPU` hooks in Frame, ORBextractor and Tracking.
- `custom_openvx/`: the data-flow extraction. It contains the CUDA kernels `scale.cu`, `gaussian.cu` and `fast.cu`, plus CPU nodes for grid, quadtree, angle and ORB descriptors.
- `CMakeLists.txt`: options USE_CUSTOM_VX, USE_CUSTOM_VX_GPU, USE_PIPELINE, WAIT_PIPELINE and SYNC_TYPE. `build_all.sh` builds all 27 combinations. Only `mono_kitti` is built, and CUDA is always required.
- `Dockerfile`: upstream, using CUDA 10.2, OpenCV 3.4.3 and ROS Melodic.
- Paper: the title and authors are in the README, with a link to a Dropbox PDF. Crossref confirms the DOI 10.1109/IROS40897.2019.8967814 for that exact title.

## Steps

1. **Upstream Dockerfile.** `docker build .` fails at once with `dockerfile parse error on line 50: unknown instruction: &&`: the `mv ORB_SLAM2 src` line has no trailing `\`. It also calls `source` under `/bin/sh` and runs `apt install` without `-y`. Its base image `nvidia/cuda:10.2-cudnn8-devel-ubuntu18.04` (and `10.2-devel-ubuntu18.04`) is no longer on Docker Hub, so I didn't try to repair it.
2. **New image** `docker/Dockerfile.demo`:
   - Base: `nvidia/cuda:11.1.1-devel-ubuntu18.04` (sm_86 needs CUDA ≥ 11.1).
   - OpenCV 3.4.16 with contrib. 3.4.3 does not build with CUDA 11; CMake accepts 3.4.16 for the requested `OpenCV 3.4.3`. Only the needed modules are built, with `CUDA_ARCH_BIN=8.6` as a build arg.
   - Pangolin v0.6, then the bundled DBoW2/g2o, then the library and `mono_kitti` with `USE_CUSTOM_VX=ON USE_CUSTOM_VX_GPU=ON`.
   - No ROS, which is only needed for the optional ROS examples.
   - Ends with non-root `USER slam` and `CMD run_demo.sh`.
3. **Build errors fixed:**
   - The first attempt used `cmake -S/-B` and `cmake --build -j`, which are not in Ubuntu 18.04's CMake 3.10. Changed to `-H/-B` and `-- -jN`.
   - Then `/usr/local/include/opencv/cv.h:65:10: fatal error: opencv2/photo/photo_c.h: No such file or directory`, because ORBextractor.h includes `opencv/cv.h`. Fixed by adding photo, video, objdetect and ml to `BUILD_LIST`.
   - With that, the build succeeded. CMake reported "Custom OpenVX build! / Custom OpenVX, run on GPU / NOT Pipelined feature extraction".
4. **Data.** `docker/fetch_kitti_raw.sh` downloads the raw synced drive 2011_09_30_drive_0016 (1.1 GB) and extracts `image_00` and `oxts`. `kitti_raw_to_odometry.py` then writes `image_0/NNNNNN.png` (1226x370, matching `KITTI04-12.yaml`) for the first 271 frames, which is the length of odometry sequence 04. It also writes `times.txt` (seconds from the first frame) and `gt_oxts.txt`, the GPS positions in a local Mercator frame as in the KITTI devkit. Locally the zip already in another replication's scratch directory was reused.
5. **Demo.** `docker/run_demo.sh` runs `mono_kitti` under `xvfb-run`, because the Pangolin viewer is hard-coded on. The run uses the default real-time simulation at 10 fps. The script then:
   - counts frames that are initialised and not lost, using the `times.txt` that `mono_kitti` writes;
   - runs `docker/evaluate_ate.py`: it matches poses by timestamp, aligns with Umeyama Sim(3) (scale included, since the setup is monocular) and computes the ATE RMSE;
   - prints PASS if at least 80% of frames are tracked and the ATE RMSE is at most 2 m.
6. **Comparison run.** In a throwaway container I built the same repository with `USE_CUSTOM_VX=OFF` (the original ORB-SLAM2 extractor) and ran it on the same sequence.
7. **Resource limits.** All containers ran with `--cpus=3`, builds used `--cpuset-cpus 0-2` with `JOBS=3`, and every GPU run used `--gpus all`. Before each GPU run, `nvidia-smi` showed no other process and 30–32 °C; the peak during runs was 39 °C, with about 470 MB of GPU memory used by the process. Clocks, power and driver settings were not touched.

## Result

Full sequence (`run1.log`):

```
[demo] GPU: NVIDIA GeForce RTX 3090, 595.112.07
[demo] mono_kitti exit code 0 after 32 s
[demo] frames: 271, tracked (initialised, not lost): 270, keyframes: 150
[demo] median tracking time: 0.0141853
[demo] mean tracking time: 0.0153576
[eval] matched poses: 270 of 271 ground-truth frames
[eval] trajectory length (gt): 392.4 m, sim3 scale: 26.965
[eval] ATE RMSE: 0.313 m, mean: 0.247 m, max: 1.038 m
[demo] RESULT: PASS
```

Second run with `DEMO_END_FRAME=150`: 149 of 150 frames tracked, 83 keyframes, median tracking 13.7 ms, PASS.

Standard ORB-SLAM2 configuration (`USE_CUSTOM_VX=OFF`, same host, same 3 CPUs): median tracking 21.6 ms (mean 22.3 ms), 270 of 271 frames tracked, ATE RMSE 1.02 m.

The GPU data-flow extraction is therefore about 1.5 times faster per frame on this desktop. Each ATE figure comes from a single run, and ORB-SLAM2 is not deterministic across runs, so the ATE difference between the two configurations should not be read as an accuracy result.

## How to reproduce

```
git clone -b osrr-replication https://github.com/OpenSourceRoboticsRepos/xaldyz__dataflow-orbslam.git
cd xaldyz__dataflow-orbslam
docker build -f docker/Dockerfile.demo --build-arg JOBS=3 --build-arg CUDA_ARCH_BIN=8.6 \
    -t osrr/xaldyz__dataflow-orbslam:demo .      # set CUDA_ARCH_BIN to your GPU's compute capability
docker/fetch_kitti_raw.sh <data>                 # 1.1 GB KITTI raw download (KITTI licence), needs wget, unzip, python3
docker run --rm --gpus all --cpus=3 --name osrr_dfslam -v <data>/seq04:/data:ro osrr/xaldyz__dataflow-orbslam:demo
```

Options: `-e DEMO_END_FRAME=150`, `-e DEMO_ATE_MAX=2.0`, `-e DEMO_MIN_TRACKED=0.8`, and `-e DEMO_OUT=<dir>` to keep the trajectories (mount a writable volume). The full odometry sequence 04 from the KITTI odometry set (`image_0/`, `times.txt`) can be mounted instead; without `gt_oxts.txt` only the tracking check is done.

## Limitations / notes

- The paper's experiments are not reproduced. They measure real-time frame rates and frame drops on a Jetson TX2 (JetPack 4.2.2), on KITTI sequences 03–06, across the pipeline and sync variants. Only sequence 04 ran here, on an x86 RTX 3090, with the non-pipelined GPU variant (`USE_PIPELINE=OFF`, `SYNC_TYPE=0`). The 1.5x speedup over the standard extractor agrees with the paper's claim in kind, but it was not compared with the paper's numbers.
- A GPU is required: CMake always uses `cuda_add_library`. A CPU variant of the data-flow graph exists (`USE_CUSTOM_VX_GPU=OFF`) but still needs CUDA and OpenCV CUDA to build, and was not run.
- Ground truth comes from the raw OXTS GPS/IMU positions, not the odometry `poses/04.txt` file. The comparison covers positions only, and the lever arm between camera and IMU is ignored. This is fine for an almost straight sequence of about 390 m.
- Only `KITTI04-12.yaml` sets `Camera.width`/`height`. Other sequences need those values added to their YAML.
- ROS nodes (`Examples/ROS`) were not built.
- `CMakeLists.txt` uses `-march=native`, so the image is tuned to the CPU it was built on.
- The upstream tracked files are unchanged.
