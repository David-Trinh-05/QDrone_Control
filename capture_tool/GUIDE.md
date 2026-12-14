# QDrone capture tool: read-only, no motor control

English translation of [HUONG_DAN.md](HUONG_DAN.md). The Vietnamese file is the original. The section on how an assistant reads the live files is left out.

## What is implemented

- Model: `QDrone_Capture.slx`
- There is no HIL Write: the PWM/digital/analog output channels are empty and every output-write flag at initialisation and termination is off.
- Reads analog 0-4 (battery on channel 4), gyro, accelerometer, magnetometer, barometer pressure and temperature.
- Telemetry is requested at a 0.001 s period. This is the read period; it does not mean every sensor has a new physical sample at 1 kHz.
- Optical flow is computed from the downward camera every 0.033 s.
- By default the downward image is recorded every 0.099 s (about 10.1 FPS); RGB, Depth and left/right IR every 0.495 s (about 2.02 FPS).
- Images are stored with their raw pixels (uint8 or uint16), without lossy compression. Frame numbers and timestamps are in `frames.csv`.
- The dashboard, the quick-look PNG images and `latest.json` update about once per second.
- Lost TCP samples, stale data, connection errors and the no-data state are reported separately.

## What is missing

The model that was checked has no range sensor. It does not measure motor RPM or the FrSky commands in the sensor-only model. It does not derive a position in metres, tune flight gains, fly by itself or hold a position.
The camera timestamp is the read time on the target clock, NOT a hardware exposure timestamp.
Depth images stay uint16; the depth scale and intrinsics are not recorded, so a pixel value must not be treated as metres.
The five cameras share a software clock but their exposure is not hardware-synchronised.

## First run

1. Put the drone down, Disarm, remove the propellers. Stop every running Stabilizer, Read_Cameras, Read_IMU and Mission Server target.
2. In MATLAB:

   ```matlab
   cd('<repo_folder>');
   addpath(fullfile(pwd,'capture_tool'),fullfile(pwd,'optical_flow'));
   rec = open_capture_tool;
   ```

3. In the `QDrone_Capture` window choose QUARC > Build. Build may upload files to the drone but it is not Start.
4. Choose QUARC > Start. The dashboard connects by itself to telemetry on TCP 18910 and to the images on 18911-18915 at IP 192.168.2.52.
5. Wait for data. Keep the drone still; check that the telemetry age is low, the sample count grows and the cameras show new images.
6. Press STOP RECORDING when done; then QUARC > Stop the `QDrone_Capture` model.

Do not run the capture model together with a flight model; HIL is set to exclusive to detect double use of the board.
To change the IP:

```matlab
build_qdrone_capture(true,'192.168.2.52');
rec = open_capture_tool('192.168.2.52');
```

Close `QDrone_Capture` before regenerating the diagram with `build_qdrone_capture`.

## Reducing Wi-Fi load / camera options

By default all images can use about 7 MB/s and about 400 MB per minute on disk. This is an estimate; check the real size in `latest.json`.
If the Wi-Fi is not enough, stop the target, close the model and capture only the downward camera:

```matlab
build_qdrone_capture(false);
```

Then Build/Start again. Camera ports that are absent show as not connected; telemetry is still recorded.
To record the downward camera at the full 30.3 FPS:

```matlab
build_qdrone_capture(true,'192.168.2.52',0.033);
```

Check the dropped samples and the disk write rate. The IR/RGB/Depth cameras still run at about 2.02 FPS.
Telemetry only (no image streams):

```matlab
rec = open_capture_tool('192.168.2.52',false);
```

## Hand-held tests

Each test lasts 10-20 s. Choose the test name in the dropdown, then press MARK STAGE just before doing it.

- `stationary`: put it on a flat surface and keep it still for 20 s.
- `translate_forward`: keep heading and height, move forward/backward in the marked segments.
- `translate_right`: keep heading and height, move left/right.
- `rotate_roll`, `rotate_pitch`, `rotate_yaw`: rotate slowly about one axis, limiting the motion of the camera centre.
- `raise_lower`: raise/lower slowly in the same place.
- `lighting`: keep the same motion but change the light or the floor.

Fill in Distance m and Height m from a ruler when you have one; leave NaN if unknown. Do not enter estimated values as reference data.
Press MARK STAGE when going back to `stationary` or `end` to mark the end of the previous test.
The assessments on the dashboard are hints for checking the data, not a flight-safety certification.

## Reading the session while it runs

The dashboard runs locally and updates by itself. The same state is available as files:

- `capture_sessions\active_session.json`: the path of the current session.
- `<session>\latest.json`: the latest measurements, the data age, the quality, errors and the number of lost samples.
- `<session>\latest_camera_1.png`: the downward camera image. Cameras 2-5: RGB, Depth, left IR, right IR.

## Stored data

Each session is in `capture_sessions\YYYYMMDD_HHMMSS_<id>`:

- `session.json`: configuration, timestamp limits and the missing components.
- `telemetry.csv`: every telemetry packet received; `host_receive_utc_s` is the receive time and not on the same clock as `target_s`.
- `events.csv`: test markers and the distance/height measured by hand.
- `camera_1.bin` ... `camera_5.bin`: raw pixels, in MATLAB column order.
- `frames.csv`: id, seq, target_s, host_receive_utc_s, epoch, byte_offset, payload_bytes and the image size.
- `latest.json`, `latest_camera_N.png`: snapshots for monitoring.
- `report.json` and `REPORT.txt`: the report written when recording stops.
- `VALIDATION_ONLY.txt` if it is a synthetic session made for testing.

Read back one frame:

```matlab
image = read_qdrone_frame(rec.Session,1,1);
imshow(image);
```

Regenerate the report after stopping:

```matlab
qdrone_capture_report(rec.Session);
```

For the depth frames, `analysis/depth_report.py` summarises the range per frame.

## Verification

See `capture_tool\validation.log`. The tests cover the optical-flow algorithm, TCP fragmentation, a real TCP loopback on localhost, grey/RGB/depth pixels, model update, the absence of HIL Write, C code generation for the packet, the dashboard on connection loss and saving/reading back raw images.
The traffic of five cameras over Wi-Fi to the drone has not been checked, and no flight test has been done.
