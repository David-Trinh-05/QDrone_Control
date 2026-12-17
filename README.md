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

`analysis/height_report.py` reads a `height.csv` log, splits it into runs, and compares raw and filtered height. Three runs recorded on the QDrone on the same day (runs 1-2 in one log, run 0 in an earlier log):

| Run | Samples | Duration | Sample-to-sample std, raw → filtered | Drift, raw → filtered |
|---|---|---|---|---|
| 0 | 640 | 109 s | 0.456 → 0.042 m | −0.43 → −0.41 m |
| 1 | 2884 | 455 s | 0.456 → 0.040 m | +0.43 → +0.41 m |
| 2 | 2167 | 340 s | 0.455 → 0.037 m | −0.95 → −0.93 m |

Filtering reduced the standard deviation of consecutive height differences by about 11×. Slow drift persisted. Its cause and absolute height accuracy remain unknown without a reference measurement. Tracked in [#2](https://github.com/David-Trinh-05/QDrone_Control/issues/2).

```bash
python3 analysis/height_report.py path/to/height.csv   # the log itself is not in the repository
python3 analysis/flight_report.py path/to/saved_data/Stabilizer_QDrone_048378   # per-flight summary of QUARC log pairs
python3 analysis/height_truth_report.py height_sessions/SESSION   # inspect individual markers
python3 analysis/validation.py aba height_sessions/SESSION        # validate one cycle and score it
python3 analysis/depth_report.py path/to/capture_sessions/<session>   # RealSense depth ranges
python3 analysis/flight_report.py <folder> --json r.json && python3 analysis/plot_flights.py docs/flight_summary.png r.json   # chart; needs matplotlib
cd analysis && python3 -m unittest -v   # also run in CI; the MATLAB/QUARC parts need MATLAB and the drone, so CI does not cover them
```

### Results: flight logs

`analysis/flight_report.py` summarises QUARC log pairs (`QDrone_*.mat` + `Stabilizer_*.mat`) per session. "Powered" means the thrust command is above 4 N; the logs have no arm gate, so this does not prove the vehicle was airborne. The ten sessions shown below each have at least one second above the command threshold. They were recorded on 4-6 Nov with the Quanser stock Stabilizer and early variants, before the current Flow Assist pair, so they are a baseline and not a result of Flow Assist.

**Correction to the battery columns.** The original analysis counted every sample from the first to the last thrust command above 4 N, including intervening pauses. The table and chart retain those published aggregates. Gyro RMS and motor saturation use only commands above 4 N. The updated JSON also reports voltage fractions restricted to those commands under `powered_battery_*`. Powered duration estimates the number of selected samples times the median logged period.

| Session (Nov 2026) | Powered | Gyro RMS | Motor at limit | Battery below 10.5 V | Battery below 9 V |
|---|---|---|---|---|---|
| 04, 10:05 | 55 s | 11.0 °/s | 0.1 % | 36 % | 15 % |
| 05, 13:04 | 44 s | 14.4 °/s | 2.2 % | 55 % | 0.2 % |
| 05, 13:08 | 44 s | 10.5 °/s | 1.3 % | 51 % | 24 % |
| 05, 14:17 | 19 s | 5.7 °/s | 0 % | 63 % | 25 % |
| 05, 14:41 | 40 s | 31.0 °/s | 16.9 % | 0 % | 0 % |
| 06, 13:03 | 22 s | 35.6 °/s | 1.2 % | 0 % | 0 % |
| 06, 14:44 (optical-flow variant) | 34 s | 21.0 °/s | 3.0 % | 0 % | 0 % |
| 06, 14:49 | 12 s | 24.0 °/s | 2.2 % | 0 % | 0 % |
| 06, 17:23 | 46 s | 24.6 °/s | 1.2 % | 0 % | 0 % |
| 06, 17:30 | 38 s | 24.0 °/s | 3.2 % | 0 % | 0 % |

The first four rows had 36–63% of command-span samples below 10.5 V after a nine-sample median filter. Three had 15–25% below 9 V. The remaining rows had no filtered readings below 10.5 V in that span. These readings cannot distinguish a weak pack from measurement effects or establish the controller response.

![Gyro RMS and low-voltage sample fractions across each command span](docs/flight_summary.png)

- On 05 Nov 14:41, 17 % of the motor commands sat at the limit while the gyro RMS was 31 °/s, the worst session for control authority.
- The analysis reports excluded sessions separately. Empty, truncated and misaligned recordings are excluded.

The raw logs belong to the lab and are not in the repository; only these aggregates are.

**[Validation review](docs/validation-review.md)** · Audit paired QUARC clocks, score independent height markers and review tracking or fallback traces. The review includes data requirements and a team sign-off form.

### Next steps

- **Ground-truth height** (issue [#2](https://github.com/David-Trinh-05/QDrone_Control/issues/2)): the barometric drift above cannot be judged without a measured height. The ruler test is in `capture_tool/KIEM_CHUNG_DO_CAO.md` and the [validation procedure](docs/validation-review.md) explains the required evidence.
- **Low-battery behaviour:** the models raise a Low Battery flag at 10.5 V. In the FA model the flag is wired to the LED colour logic and the telemetry packet; a text search of the `.mdl` found no link to the motor command path, which is not proof. The logs do not record the flag. Confirm the wiring in Simulink and log the flag with the thrust command. This needs MATLAB and the drone.
- **Everything that needs the drone** is listed with steps in [docs/HARDWARE_TODO_VI.md](docs/HARDWARE_TODO_VI.md) (Vietnamese).
- **RealSense depth:** `capture_tool/build_qdrone_capture.m` can add the RealSense RGB/IR/depth streams (about 2 Hz recording), and `analysis/depth_report.py capture_sessions/<session>` reports the valid-pixel fraction and the range (median, 5th and 95th percentile) in the centre window of each depth frame. It is tested only on synthetic frames: the saved capture sessions were made with `include_realsense=false`, so no real depth data exists yet, and nothing in the control path uses it. The depth unit is assumed to be millimetres. The Quanser guide describes only the optical-flow camera as downward-facing, so confirm how the RealSense is mounted before using it: a forward-facing camera gives obstacle distance, not height above ground.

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

Read the [FA setup guide](optical_flow/FA_FLIGHT_SETUP.md) (English; [Vietnamese original](optical_flow/FA_FLIGHT_SETUP_VI.md)) and the [verification pipeline](optical_flow/FA_DEPLOYMENT_PIPELINE_VI.md) (Vietnamese), and the code in `setup_fa_timing_trial.m`/`setup_fa_bounded_trial.m` for the timed/bounded stages. Do not rely on the ground-verification evidence from another machine; collect and verify your own with your actual camera and mounting.

## Sensor capture and QGroundControl

This is a separate mode. Do not run it at the same time as the control pair, because both use the same hardware. Open `QDrone_Capture_IMU.slx` and Build/Start it with QUARC after stopping the flight models. Use `capture_tool/open_capture_tool.m` with the camera model when you need to record data; see the [capture guide](capture_tool/GUIDE.md) (English; [Vietnamese original](capture_tool/HUONG_DAN.md)).

For QGC, from PowerShell in the repository folder:

```powershell
python -m venv qgc_bridge/.venv
./qgc_bridge/.venv/Scripts/python.exe -m pip install -r qgc_bridge/requirements.txt
./qgc_bridge/.venv/Scripts/python.exe qgc_bridge/qdrone_to_qgc.py --help
./qgc_bridge/.venv/Scripts/python.exe qgc_bridge/qdrone_to_qgc.py
```

The bridge reads TCP `192.168.2.52:18910` and sends MAVLink over UDP to `127.0.0.1:14550`. Only one client can use the telemetry stream at a time; close the capture dashboard while the bridge uses this port. See the [QGC guide](qgc_bridge/GUIDE.md) (English; [Vietnamese original](qgc_bridge/HUONG_DAN.md)). Offline Python tests:

```powershell
./qgc_bridge/.venv/Scripts/python.exe -m unittest discover -s qgc_bridge -p 'test_*.py' -v
```

## Copyright notes

The original Quanser models and libraries remain the property of their respective owners; this code base has not added a new distribution licence.
