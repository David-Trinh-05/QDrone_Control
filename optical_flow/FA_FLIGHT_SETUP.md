# Configuring Flow Assist from measured values

English translation of [FA_FLIGHT_SETUP_VI.md](FA_FLIGHT_SETUP_VI.md). The Vietnamese file is the original.

Status: a drift-reduction controller, the SB -1/0/+1 switch and a Disarm test mode exist. Nothing has been flown with it. The project has no camera calibration, no measured image orientation and no nominal camera-to-floor distance yet. Do not replace them with guesses. Without a range sensor, the gain and the lever-arm compensation still depend on height; this is not position hold in metres.

## 1. Check the current configuration

```matlab
cd('<repo_folder>');
addpath(fullfile(pwd,'optical_flow'));
configure_fa_flight;
```

The command does not talk to the drone and does not change any model. Values that are still 0 are reported as missing.

## 2. Create the cameraParams file

### Capture raw images in each pose

Remove the propellers, Disarm, and stop the Stabilizer and Mission models before using the Capture model. Prepare a flat printed black-and-white checkerboard, for example 9 × 7 squares. Measure the side of one square in mm after printing. Put the board in view of the downward camera with enough light.

```matlab
cd('<repo_folder>');
addpath('capture_tool','optical_flow');
rec = open_capture_tool('192.168.2.52',true);
```

Build, Download and Start the `QDrone_Capture` model with QUARC. Wait until the downward camera image updates on the dashboard. Keep the board still in each pose and run once per pose:

```matlab
save_fa_calibration_image(rec);
```

Move the board to the centre of the image, to the four corners, tilt it in two directions and change the distance while the whole board stays clearly visible. Take 20-30 different poses. The function checks that the image is new, comes from the 640 × 480 camera and contains a detectable checkerboard before it saves the raw PNG. Images with an overlay and screenshots must not be used for this step.

When done, press STOP RECORDING on the dashboard, then stop the Capture target.

```matlab
imageFolder = fullfile(rec.Session,'calibration_images');
squareSize_mm = input('Measured square side in mm: ');
cameraParams = calibrate_fa_camera(imageFolder,squareSize_mm);
figure; showReprojectionErrors(cameraParams);
figure; showExtrinsics(cameraParams);
```

Before using the result, check for images with large errors, blurred images and the coverage of the board. Then measure the camera-to-floor distance and determine which side of the image is the top relative to the body. Use these results and measurements to configure the shadow stage in section 3.

Collect at least 15 (preferably 20-30) clear checkerboard images with many angles and positions, from the 640 × 480 flow camera itself, and measure the square size. Do not use images from a PC camera or the RealSense in place of the OV7251. `cameraCalibrator` is available in this MATLAB to check the point distribution and the reprojection errors. Or run the offline helper:

```matlab
cameraParams=calibrate_fa_camera(imageFolder,squareSize_mm);
```

`imageFolder` is the folder of real images and `squareSize_mm` is the measured square side. The result is `optical_flow/fa_camera_params.mat`. The helper does not access the camera or the hardware. Read and check the result before using it; a small reprojection error alone is not a reason to trust the calibration.

Determine which edge of the image is the TOP relative to the body (`nose`, `tail`, `left`, `right`) and measure the distance from the camera to the floor along the optical axis with the body level at the test height. R cam->body and the offset `[0.10;0;-0.03]` m must match the real mounting.

## 3. Shadow stage: test on the ground

Disarm, Stop, Save the FA Stabilizer. Once you have real values:

```matlab
configure_fa_flight(cameraFile,height_m,imageTop,'shadow',true);
```

`cameraFile`, `height_m` and `imageTop` are measured data, not defaults. The function backs up the model, sets stage 2, loads fx/fy/R/h, runs the shared MEX zero-flow check, updates the diagram, saves and builds locally. It does not download, Start or Arm. If the MEX is loaded by MATLAB and has to be rebuilt after a change to the C code:

```matlab
clear qdrone_fa_step qdrone_fa_mex
```

Then run `optical_flow/build_fa_native.cmd` from PowerShell and return to MATLAB. A new DLL/MEX was built and 13 native tests passed; the new wrapper and helper still need to be checked in MATLAB on your machine.

Run the FA pair with the current QUARC procedure, still Disarmed, with the propellers removed for the sensor test. Flip SB up and then down to get request 2. Stage 2 only computes diagnostics while Arm=0; the angle command output is always the manual command. Status 9 means the shadow is being computed. If Arm happens by accident in stage 2, the shadow gate turns off; it does not turn into FA control. This mode is not a hard lock of all the motors: the original Arm/motor mechanism still exists, so do not Arm during the test.

Keep the measured floor distance, a textured floor and enough light. Record the observed movement segments in body terms: forward/backward/left/right and rotation about the centre of gravity without deliberate translation; record the start and end timestamp of each segment, each longer than 0.5 s after the flow is good enough. Stop to close the log. Do not use data from a frozen camera or from the wrong image source.

```matlab
verification=verify_fa_shadow_log(logFile,intervals);
```

Each row of `intervals` is `[start_s end_s motion]`; motion +1 forward, -1 backward, +2 left, -2 right, 0 rotation about the CG. All 5 types must be present, with at least 100 status-9 samples in each segment. Timestamps come from the QUARC log/model time; do not invent them. The helper checks Disarm over the whole log, output passthrough, that stage/R/config do not change, the sign of the proxy/compensation angle and the rotation residual. It saves `fa_shadow_verification.mat` if it passes. This is an approximate sign check, not a certification of flight stability or an accurate velocity measurement in m/s.

## 4. Create the version that acts on the controls

After ground verification passes with exactly the same configuration, Stop/Save the model:

```matlab
configure_fa_flight(cameraFile,height_m,imageTop,'flight',true);
```

The helper refuses if the ground verification is missing or if the fx/fy/h/gain/R values do not match. The new stage 1 allows adding a compensation angle when Arm/throttle and the other gates are satisfied. The current limits, slew and angle/I control are kept. The stage 1 local build does not download, Start or Arm by itself. Try it on a suitable rig first to assess the interaction between the angle loop and the load; the earlier roll offset is not considered handled. The ground check of the direction must not be taken as a confirmation of stable flight.

SB up/middle always requests Angle; only down requests FA. When throttle, lateral stick, tilt, rate, quality or age do not meet the conditions, the compensation is 0. Throttle and yaw keep the current control; no altitude hold or heading hold is added. Losing the flow returns to Angle and does not land by itself. Without a range sensor, the drone cannot detect that it has left the reference height range; the mode must not be claimed to work at every height.

## Not yet done

- No images or measurements from the real camera exist to run the calibration.
- No stage 2 log from the drone exists to run the verification.
- The two new calibration/profile helpers have not been updated and built in the user's MATLAB.
- Nothing has been downloaded, Started or Armed, and stage 1 has not been enabled on the current model.

`flow_assist_config.m` still creates the locked default 0. Use the profile helper for the existing FA version; running the whole setup again recreates the locked configuration and does not apply a saved profile by itself.
