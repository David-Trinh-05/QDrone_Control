# Connecting the QDrone to QGroundControl to view sensors

English translation of [HUONG_DAN.md](HUONG_DAN.md). The Vietnamese file is the original. For the full-telemetry variant see [FULL_TELEMETRY_VI.md](FULL_TELEMETRY_VI.md) (Vietnamese), which sends every available sensor field or builds a telemetry branch from the Stabilizer with tilt angles, Arm/mode and motor commands. The steps below use the capture source.

Bridge: `QDrone_Capture_IMU` or `QDrone_Capture` on the drone → TCP 18910 → Python on the PC → MAVLink UDP 127.0.0.1:14550 → QGC on the same PC.

The capture build sends HEARTBEAT (1 Hz), HIGHRES_IMU (up to about 20 Hz), BATTERY_STATUS, SYS_STATUS (1 Hz) and NAMED_VALUE_FLOAT (2 Hz per field). Acceleration is in m/s², gyro in rad/s and the battery voltage in mV in MAVLink. If the source packet has magnetometer, pressure or temperature, they are sent as well. ATTITUDE angles, GPS, position and altitude are not sent from the capture stream. The standard messages convert the Quanser FLU axes to MAVLink FRD; named values keep the original axes.

QGC shows a generic vehicle, standby/disarmed, for the sensor converter; this is not the arm state of the Stabilizer model. The bridge only reads TCP from the drone and does not forward QGC commands to it. The only parameters are the read-only `BRG_*` bridge settings; there are no PID gains. The mission list is empty and flight commands are not forwarded. A connection counts as working when real data increases in the MAVLink Inspector.

## 1. Preparation

- Disarm and remove the propellers for bench checks.
- The PC and the drone are on the same network; the current configuration is PC 192.168.2.5, drone 192.168.2.52. Keep the subnet mask of the network the QDrone uses; for /24 it is 255.255.255.0.
- Stop any running Stabilizer, Read_IMU, Read_Cameras and Mission Server models before switching to the capture model. Only one model can use the QDrone hardware.
- Close the capture dashboard / height observer and any application that reads TCP 18910, to leave that stream to the bridge.
- Install and open QGroundControl: https://docs.qgroundcontrol.com/master/en/qgc-user-guide/getting_started/download_and_install.html

PowerShell:

```powershell
cd "<repo_folder>"
Test-Connection 192.168.2.52 -Count 2
```

## 2. Install the Python libraries once

Create the virtual environment first (Python 3.10 or later) if `.venv` does not exist or you are on another machine:

```powershell
py -3.10 -m venv .\qgc_bridge\.venv
& '.\qgc_bridge\.venv\Scripts\python.exe' -m pip install -r .\qgc_bridge\requirements.txt
```

If pip reports WinError 10013 or cannot reach the network, run the install command in a PowerShell that has Internet access. pymavlink 2.4.50 was confirmed working with the serialization/loopback tests.

## 3. Run the sensor model on the drone

In the MATLAB/QUARC you use:

```matlab
cd('<repo_folder>');
addpath(fullfile(pwd,'capture_tool'));
open_system('QDrone_Capture_IMU.slx');
```

Choose **QUARC > Build**, wait for the build/download to succeed, then **QUARC > Start**. The IMU model already exists; no script is needed to regenerate it. Do not open `open_capture_tool` / `start_qdrone_capture`, because they add another TCP client. `QDrone_Capture.slx` can be used instead, but the cameras increase the load.

Once the model runs, check from PowerShell:

```powershell
Test-NetConnection 192.168.2.52 -Port 18910
```

It must show `TcpTestSucceeded : True`. The check opens and closes a connection briefly; wait a few seconds before starting the bridge.

## 4. Configure QGC

Open **Application Settings > Comm Links** and enable **UDP AutoConnect** if it exists. QGC normally listens on UDP 14550 by default.

If it is not detected automatically, turn UDP AutoConnect off and create a link by hand, so that two links do not claim the same port:

- Add / Add New Link, Name: `QDrone monitor`.
- Type: `UDP`.
- Listening/Local Port: `14550`.
- Leave Server/Remote Hosts empty, save and Connect.

QGC receives the data from Python on the same PC, so do not enter the drone IP in this UDP link. Do not choose TCP 18910 in QGC: that QUARC stream is not MAVLink.

## 5. Run the bridge

PowerShell, keep the window open:

```powershell
cd "<repo_folder>"
& '.\qgc_bridge\.venv\Scripts\python.exe' .\qgc_bridge\qdrone_to_qgc.py
```

When real data arrives, the window prints `LIVE packets=... target_s=... battery=... V`. The bridge sends HEARTBEAT only after it receives a real packet and stops when no valid packet arrives for 2 s. QGC reports a lost link after its own timeout.

If QGC runs on another machine, replace the address with the IPv4 address of the machine running QGC:

```powershell
& '.\qgc_bridge\.venv\Scripts\python.exe' .\qgc_bridge\qdrone_to_qgc.py --qgc-ip 192.168.2.5
```

The QGC machine must allow UDP 14550 on that network.

## 6. Confirm

Go to **Analyze Tools > MAVLink Inspector** (the menu name may differ by version). Choose System 1 / Component 1:

- HEARTBEAT increases at about 1 Hz.
- HIGHRES_IMU increases up to about 20 Hz; open xacc/yacc/zacc and xgyro/ygyro/zgyro. At rest the acceleration magnitude is usually close to 9.81 m/s²; the signs follow the sensor axes. Rotate the drone gently by hand to see the gyro change.
- BATTERY_STATUS increases at about 1 Hz if the voltage is valid. `voltages[0]` is the total pack voltage in mV; there is no battery percentage or current.

The Fly view has no tilt angle, no map position and no real altitude. Do not use the Arm/Takeoff/Mission buttons of QGC with this monitor build.

## Common problems

| Symptom | Check |
| --- | --- |
| The drone does not answer ping | Drone power, Wi-Fi/Ethernet, PC IP/subnet |
| TCP 18910 is not open | Is the right capture model started? The original Stabilizer model has no such port |
| TCP is open but there is no LIVE line | Close other capture clients; check that the model runs and sends data; the model must use the capture schema of 30 little-endian doubles |
| LIVE shows but QGC receives nothing | QGC listens on UDP 14550, the right `--qgc-ip`, only one QGC/link holds the port |
| A vehicle appears but parameters are missing | This monitor build has no parameter/mission protocol; check the Inspector |
| pymavlink is not installed | Run the pip command of step 2 with the `.venv` Python |

Stop with Ctrl+C in the bridge, then QUARC > Stop the capture model. To go back to flying with Simulink, stop the capture before starting the Mission Server and the Stabilizer again.

## Protocol documentation

- QGC Comm Links: https://docs.qgroundcontrol.com/master/en/qgc-user-guide/settings_view/comm_links.html
- QGC MAVLink Inspector: https://docs.qgroundcontrol.com/master/en/qgc-user-guide/analyze_view/mavlink_inspector.html
- MAVLink message fields: https://mavlink.io/en/messages/common.html

The capture source was reported to show data in QGC. The newer flight source has not been verified with the real model and drone. See `validation.log` for the local checks that were run.
