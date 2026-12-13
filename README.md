# Quanser QDrone Control

[![Analysis tests](https://github.com/David-Trinh-05/QDrone_Control/actions/workflows/analysis.yml/badge.svg)](https://github.com/David-Trinh-05/QDrone_Control/actions/workflows/analysis.yml)

**Summary**

MATLAB/Simulink + QUARC code that flies a real Quanser QDrone from a FrSky transmitter. On top of the Quanser base models it adds:

- **Flow Assist**: optical-flow processing in C (MEX and code generation) with a switch on the SB channel
- **Yaw integration** with anti-windup and gyro calibration
- **Barometric height estimation** (Kalman and low-pass/high-pass variants)
- **Sensor capture tools** and a read-only MAVLink bridge to QGroundControl (Python)

**Status:** the Flow Assist models are saved at stage 4 (bounded trial). They are not yet validated for stable flight, and Flow Assist does not hold altitude or XY position in metres.

### Results: barometric height

`analysis/height_report.py` reads a `height.csv` log, splits it into runs, and compares raw and filtered height. One log recorded on the QDrone (two runs):

| Run | Samples | Duration | Sample-to-sample std, raw → filtered | Drift, raw → filtered |
|---|---|---|---|---|
| 1 | 2884 | 455 s | 0.456 → 0.040 m | +0.43 → +0.41 m |
| 2 | 2167 | 340 s | 0.455 → 0.037 m | −0.95 → −0.93 m |

The filter cuts sample-to-sample noise by about 11×, but the slow drift is almost the same as in the raw signal, so it comes from the barometer, not from the filter. The log has no ground-truth height, so these numbers show smoothness, not accuracy. Tracked in [#2](https://github.com/David-Trinh-05/QDrone_Control/issues/2).

```bash
python3 analysis/height_report.py path/to/height.csv   # the log itself is not in the repository
cd analysis && python3 -m unittest -v   # also run in CI; the MATLAB/QUARC parts need MATLAB and the drone, so CI does not cover them
```

---

## Overview

MATLAB/Simulink + QUARC source code for flying a Quanser QDrone from a FrSky transmitter, together with an optical-flow processor, yaw integration, sensor capture and a QGroundControl telemetry bridge.

## Components

| Component | Files / folders |
| --- | --- |
| Mission Server on the Windows PC | `Mission_Server_QDrone_Manual_Flight_FrSky_FA.mdl` |
| Stabilizer on the QDrone (Linux x64) | `Stabilizer_QDrone_QGC_OF_RYPI_FA.mdl` |
| Original model pair, for comparison | `Mission_Server_QDrone_Manual_Flight_FrSky.mdl`, `Stabilizer_QDrone_048378.mdl` |
| IMU / camera capture | `QDrone_Capture_IMU.slx`, `QDrone_Capture.slx`, `capture_tool/` |
| Relative height measurement | `Read_IMU_Height_Kalman_LP_HP_Raw.slx`, the `qdrone_*height*.m` functions |
| Optical flow, SB switch, Flow Assist | `optical_flow/` (MATLAB + C) |
| Yaw integration, anti-windup, gyro calibration | `pid_diagnostics/` (MATLAB + C) |
| Read-only MAVLink telemetry | `qgc_bridge/` (Python) |

The Stabilizer name still contains `QGC`, but the QGC telemetry branch was removed from the FA pair on 2026-11-09. The FA pair uses the Mission Server/FrSky and Simulink Scope/logging. QGC does not replace the Mission Server and sends no flight commands through the bridge.

## Requirements

- A Windows machine with MATLAB/Simulink. Original environment: MATLAB R2019a, QUARC and Visual Studio 2017 x64. Other versions need to be checked for compatibility.
- MATLAB Coder, Simulink Coder and the toolboxes/blocksets the models need; Computer Vision Toolbox if you calibrate the camera with `cameraCalibrator`/`calibrate_fa_camera`.
- QUARC and the QDrone libraries/drivers supplied by Quanser, a Linux x64 target on the drone, and a FrSky transmitter recognised by Windows.
- Python 3.10+ and `qgc_bridge/requirements.txt` if you use QGC telemetry. The Simulink control part does not need Python.

The repository contains the project code only. MATLAB, QUARC, toolchains, firmware and commercial libraries must be installed separately under valid licences. No executables, MEX files, build caches or old measurement logs are included.

## Setup after downloading the code

Extract or clone the repository into any folder. In MATLAB, set the **Current Folder** to the folder containing this README and run:

```matlab
setup_project;
mex -setup C          % Pick a compatible C compiler, usually needed only once
build_mex;            % Build the old/timed FA gateways, SB and yaw-only gateways from C
run_offline_tests;    % Synthetic checks only, no drone connection
```

`setup_project` only adds paths. Do not run the `setup_*` scripts for a first start: many of them regenerate models or change the trial configuration. Use the existing FA model pair directly.

The scripts `optical_flow/build_fa_native.cmd`, `build_sb_native.cmd` and `pid_diagnostics/build_ry_native.cmd` build extra DLLs for the Python tests on Windows. In the exported `release/QDrone_Control` copy, these scripts take `MATLAB_ROOT` and `VCVARS64` from the environment; the defaults are the original environment described above.

The model-generation scripts in `capture_tool/` look for the template models `Read_IMU.slx` and `Read_Cameras.slx` in `source_models/` by default. If your template models are installed elsewhere, set `QDRONE_SOURCE_MODELS` to the folder that contains them. On Windows, the diagnostic scripts use the QUARC install folder under `ProgramFiles`, or the folder given by `QUARC_ROOT`.

## Connect and run the control pair

1. Prepare the QDrone, the FrSky transmitter and the PC following your laboratory's procedure. For bench tests, disarm and remove the propellers, and confirm the E-stop before testing the motors.
2. Current network in the models: PC `192.168.2.5`, drone `192.168.2.52`. Check **Communication**, the Mission Server address and the target URI in the QUARC configuration of both models, and change them to match your network if needed. The QUARC target manager on the drone currently uses `tcpip://192.168.2.52:17000`.
3. Stop the Capture/Read_IMU model, or any other model that holds the HIL board or camera, before running the Stabilizer.
4. Open the two models:

   ```matlab
   setup_project;
   open_system('Mission_Server_QDrone_Manual_Flight_FrSky_FA.mdl');
   open_system('Stabilizer_QDrone_QGC_OF_RYPI_FA.mdl');
   configure_fa_flight;  % Only reads and displays the current stage and parameters
   ```

5. Check that the Mission model uses QUARC Windows x64 on the PC and the Stabilizer uses QUARC Linux x64 on the drone. Check the transmitter's axis/channel mapping and the Disarm/E-stop state.
6. Build both models with QUARC. Rebuild from source on the machine you use and download the right executable to the matching target. Start only following your system's QUARC procedure, after checking the configuration. The code does not start or arm the drone by itself.
7. Watch the connection, IMU, tilt angles, gyro calibration and errors/watchdog on the Scope. Arm and fly only according to a test procedure that has been approved for your equipment. When finished, land, disarm, and stop both models.

**Configuration snapshot:** the FA models are saved at stage **4** (bounded trial), with `RYPI Enable Roll Yaw = [0;1]` (yaw integration only), and with the camera and reference-height parameters of the trial on the original machine. Exporting the code does not change these gains or this stage. This is not a general configuration for another drone or camera, and it is not a confirmation of stable flight. SB up/middle requires Angle mode; SB down requires FA when the gates are satisfied. Flow Assist has no altitude hold and no XY positioning in metres.

Read the [FA setup guide](optical_flow/FA_FLIGHT_SETUP_VI.md) and the [verification pipeline](optical_flow/FA_DEPLOYMENT_PIPELINE_VI.md) (both in Vietnamese), and the code in `setup_fa_timing_trial.m`/`setup_fa_bounded_trial.m` for the timed/bounded stages. Do not rely on the ground-verification evidence from another machine; collect and verify your own with your actual camera and mounting.

## Sensor capture and QGroundControl

This is a separate mode. Do not run it at the same time as the control pair, because both use the same hardware. Open `QDrone_Capture_IMU.slx` and Build/Start it with QUARC after stopping the flight models. Use `capture_tool/open_capture_tool.m` with the camera model when you need to record data; see the [capture guide](capture_tool/HUONG_DAN.md) (Vietnamese).

For QGC, from PowerShell in the repository folder:

```powershell
python -m venv qgc_bridge/.venv
./qgc_bridge/.venv/Scripts/python.exe -m pip install -r qgc_bridge/requirements.txt
./qgc_bridge/.venv/Scripts/python.exe qgc_bridge/qdrone_to_qgc.py --help
./qgc_bridge/.venv/Scripts/python.exe qgc_bridge/qdrone_to_qgc.py
```

The bridge reads TCP `192.168.2.52:18910` and sends MAVLink over UDP to `127.0.0.1:14550`. Only one client can use the telemetry stream at a time; close the capture dashboard while the bridge uses this port. See the [QGC guide](qgc_bridge/HUONG_DAN.md) (Vietnamese). Offline Python tests:

```powershell
./qgc_bridge/.venv/Scripts/python.exe -m unittest discover -s qgc_bridge -p 'test_*.py' -v
```

## Copyright notes

The original Quanser models and libraries remain the property of their respective owners; this code base has not added a new distribution licence.
