# Việc cần setup và triển khai trên phần cứng

Tài liệu này liệt kê những việc **chỉ làm được với drone, MATLAB/QUARC và phòng lab**. Phần phân tích bằng Python đã sẵn sàng và có test; thứ còn thiếu là dữ liệu thật. Làm theo thứ tự dưới đây trong 1–2 buổi ở lab.

Mỗi việc có: mục đích, chuẩn bị, các bước, file kết quả và lệnh phân tích chạy sau đó.

## 0. An toàn và chuẩn bị chung

- Tháo cánh quạt cho mọi bài thử trên bàn (mục 1–4). Chỉ lắp cánh khi bay thử trong lưới (mục 5).
- Công tắc **ESC disable** BẬT (đèn đỏ) khi chỉ cần đọc cảm biến, theo tài liệu Quanser `3. IMU.pdf`.
- Chỉ một model dùng phần cứng QDrone tại một thời điểm. Dừng Stabilizer, Mission Server, Read_IMU, Read_Cameras trước khi chạy model đọc cảm biến.
- Pin sạc đầy, kiểm tra điện áp bằng Battery Voltage Tester của Quanser. Ghi lại điện áp lúc bắt đầu.
- Mạng: PC `192.168.2.5`, drone `192.168.2.52`. Kiểm tra `Test-Connection 192.168.2.52 -Count 2` trước.
- Hỏi người phụ trách lab trước khi bay, và để ý quy định phòng bay.
- Cần mang: thước cuộn (đo độ cao), băng dính đánh dấu mặt sàn, bàn cờ in (mục 4), điện thoại để quay video.

Mọi file kết quả nằm trong thư mục `height_sessions`, `capture_sessions` hoặc `saved_data` trên máy Windows. Không đưa log gốc lên GitHub; chỉ đưa số liệu tổng hợp, và chỉ sau khi lab đồng ý.

## 1. Đo độ cao thật cho barometer (issue #2) — ưu tiên cao nhất

**Mục đích:** biết lỗi thật của độ cao barometer. README hiện chỉ chứng minh bộ lọc làm mượt, chưa chứng minh chính xác.

**Chuẩn bị:** thước cuộn, một điểm cố định trên drone để đo, mặt sàn phẳng, không gió (tắt quạt, đóng cửa). Cho drone bật nguồn vài phút để cảm biến ổn định nhiệt.

**Các bước** (bài A–B–A trong `capture_tool/KIEM_CHUNG_DO_CAO.md`):

1. Dừng mọi target khác. Trong MATLAB:

   ```matlab
   cd('<thu_muc_repo>');
   setup_project;
   if ~isfile('Read_IMU_Height.slx')
       restore_source_model('Read_IMU_Height');
   end
   open_system('Read_IMU_Height.slx');
   ```

2. QUARC > Build, rồi Start. Đặt drone ở mốc mặt đất, giữ yên ít nhất 20 giây. Đợi Calibration Progress = 1 và Height Valid = 1.
3. Bật bộ ghi: `observer = start_height_observer;`
4. Giữ yên 10 giây tại mốc, rồi: `mark_height_truth(0,'ground_before');`
5. Nâng cùng điểm cố định lên đúng **0,50 m** theo thước, giữ hướng, giữ yên 10 giây: `mark_height_truth(0.5,'raised_50cm');`
6. Hạ về đúng mốc, giữ yên 10 giây: `mark_height_truth(0,'ground_after');`
7. Không lấy lại mốc giữa ba bước. Dừng model.

**Mở rộng nên làm (đề xuất của mình, chưa có trong tài liệu gốc):** lặp lại bài A–B–A ở 1,0 m và 1,5 m, và lặp mỗi mức ít nhất 3 lần ở các phiên khác nhau. Một phiên chỉ cho biết lỗi của phiên đó.

**File kết quả:** `height_sessions/<phiên>/height.csv` và `ground_truth.csv`.

**Phân tích:**

```bash
python3 analysis/height_truth_report.py height_sessions/SESSION
python3 analysis/validation.py aba height_sessions/SESSION
python3 analysis/height_report.py height_sessions/SESSION/height.csv
```

Thay SESSION bằng tên thư mục thực. Mỗi phiên chỉ ghi một chu kỳ. Giữ nguyên tệp do observer tạo để đối chiếu mẫu và áp suất mốc. Chỉ công bố kết quả được lab duyệt. Kiểm tra từng mục của issue #2 trước khi đóng.

## 2. Ghi phiên capture có RealSense

**Mục đích:** có dữ liệu depth thật để chạy `analysis/depth_report.py`, và biết RealSense gắn hướng nào. Các phiên capture hiện có đều ghi với `include_realsense=false`.

**Các bước:**

1. Dừng mọi target khác. Chụp ảnh drone và ghi lại RealSense nhìn về hướng nào.
2. Tạo lại model capture có RealSense, đóng `QDrone_Capture` trước khi tạo:

   ```matlab
   addpath(fullfile(pwd,'capture_tool'),fullfile(pwd,'optical_flow'));
   build_qdrone_capture(true,'192.168.2.52');
   rec = open_capture_tool('192.168.2.52');
   ```

   Nếu Wi-Fi quá tải, xem mục "Giảm tải Wi-Fi" trong `capture_tool/GUIDE.md`.
3. QUARC > Build, Start. Đợi ảnh cập nhật; mở `latest_camera_2.png` (RGB) và `latest_camera_3.png` (Depth) trong thư mục phiên để xem RealSense đang nhìn gì.
4. Đặt drone cố định, hướng RealSense vào một bức tường hoặc tấm phẳng. Đo khoảng cách thật bằng thước ở khoảng 0,5 m, 1 m và 2 m, giữ yên 10 giây mỗi mức. Dùng ô Distance m trên dashboard và MARK STAGE.
5. Bấm STOP RECORDING, rồi dừng model.

**Phân tích:**

```bash
python3 analysis/depth_report.py capture_sessions/<phiên>
```

So khoảng cách trung vị với số đo thước ở từng mức. Nếu lệch đều một hệ số, đơn vị depth khác 1 mm: chạy lại với `--unit-m`. Depth scale và intrinsics chưa được ghi lại, nên số đo thước là cách duy nhất để kiểm.

Ghi vào README: RealSense hướng nào, và khoảng cách đo đúng bao nhiêu. Nếu nó hướng ra trước thì chỉ dùng cho vật cản, không dùng cho độ cao.

## 3. Ghi cờ Low Battery cùng lệnh lực đẩy

**Mục đích:** các chuyến bay 4–5/11 có 36–63% thời gian có đẩy lực dưới 10,5 V. Log chưa ghi cờ Low Battery, nên không biết cờ có tác động gì.

**Điều đã biết từ model:** trong `Stabilizer_QDrone_QGC_OF_RYPI_FA.mdl`, khối `Check Battery level` so điện áp với 10,5 V; cờ nối vào khối `LED Color Assignment` (đèn LED) và gói telemetry. Tìm kiếm văn bản trong file `.mdl` không thấy nó nối vào đường lệnh motor, nhưng đó chưa phải bằng chứng. Cần xác nhận trong Simulink.

**Các bước:**

1. Mở model, chuột phải cờ `Low Battery (0,1)` và theo dây (Highlight Downstream) để xem nó đi đâu. Ghi lại.
2. Nếu muốn ghi cờ: thêm tín hiệu vào Mux của `stabilizer_data` (hoặc một To Host File riêng). Thêm cột vào `analysis/flight_report.py` sau khi biết số hàng mới. Việc này sửa model, nên làm trên bản sao.
3. Thử trên bàn, **ESC disable BẬT, tháo cánh**: dùng nguồn/pin yếu hoặc tạm hạ ngưỡng trong bản sao model để thấy cờ chuyển 0 → 1 trong log.
4. Với mọi chuyến bay: bắt đầu bằng pin đầy, hạ cánh sớm khi điện áp đọc dưới 10,5 V.

**Phân tích:** `python3 analysis/flight_report.py saved_data/Stabilizer_QDrone_048378` và cập nhật bảng "flight logs" trong README.

## 4. Hiệu chuẩn camera và Flow Assist shadow (trên mặt đất)

**Mục đích:** Flow Assist chưa có calibration camera, hướng ảnh hoặc khoảng cách camera–sàn đã đo. Đây là điều kiện bắt buộc trước khi bật Flow Assist có tác động điều khiển.

Làm theo `optical_flow/FA_FLIGHT_SETUP.md` (bản tiếng Anh; bản gốc `FA_FLIGHT_SETUP_VI.md`):

1. In `optical_flow/checkerboard_9x7_20mm_A4.svg` ở **tỉ lệ 100%**, dán lên mặt phẳng cứng, đo ô vuông bằng thước (phải là 20 mm; nếu khác thì dùng số đo thật).
2. Tháo cánh, Disarm. Chụp 20–30 tư thế bằng `save_fa_calibration_image(rec)` với camera hướng xuống (640 × 480), không dùng RealSense hay camera PC.
3. `cameraParams = calibrate_fa_camera(imageFolder, squareSize_mm);` rồi xem sai số reprojection và ảnh bị loại.
4. Đo khoảng cách camera–sàn dọc trục quang, và xác định cạnh TRÊN của ảnh so với thân (nose/tail/left/right).
5. `configure_fa_flight(cameraFile,height_m,imageTop,'shadow',true);` rồi chạy cặp FA ở chế độ Disarm, tháo cánh. Ghi các đoạn tiến/lùi/trái/phải/xoay, mỗi đoạn dài hơn 0,5 s, kèm timestamp.
6. `verification = verify_fa_shadow_log(logFile, intervals);` phải PASS cho đủ 5 loại chuyển động.

**Chưa nên làm:** `configure_fa_flight(...,'flight',true)` chỉ sau khi bước 6 PASS với đúng cùng cấu hình, và thử trên giá trước.

## 5. Bay thử và bằng chứng

Chỉ làm sau khi có lab đồng ý, trong lưới bay, có người phụ trách, pin đầy.

- Bay với cặp FA ở chế độ gốc (SB lên/giữa = Angle). Quay video từ ngoài, ghi lại giờ bắt đầu và tên model.
- Giữ log `saved_data` của chuyến bay. Chạy `flight_report.py` rồi `plot_flights.py` để cập nhật biểu đồ.
- Video ngắn (15–30 s) và ảnh drone là thứ README còn thiếu nhất cho người xem.

## 6. Cầu nối QGroundControl (kiểm tra nhanh)

Nếu cần dùng QGC để xem cảm biến khi thử, làm theo `qgc_bridge/GUIDE.md`. Kiểm tra bằng MAVLink Inspector: HEARTBEAT khoảng 1 Hz, HIGHRES_IMU tăng, gia tốc khi đứng yên gần 9,81 m/s². Không dùng nút Arm/Takeoff/Mission của QGC với bản monitor.

## 7. Sau khi có dữ liệu

| Việc | Ở đâu |
| --- | --- |
| Cập nhật sai số độ cao thật | README, mục "Results: barometric height". Đối chiếu kết quả với yêu cầu của issue #2. |
| Cập nhật hướng và độ chính xác RealSense | README, mục "Next steps" |
| Cập nhật bảng và biểu đồ bay | README, mục "Results: flight logs", `docs/flight_summary.png` |
| Xin lab đồng ý đăng số liệu tổng hợp | Hỏi lab trước khi push |
| Lưu log theo quy định của lab | Thư mục dữ liệu riêng ngoài Git. Chỉ đưa số liệu đã được duyệt vào báo cáo công khai. |

## Danh sách kiểm nhanh

- [ ] Pin sạc đầy, ghi điện áp bắt đầu
- [ ] 1. Đo A–B–A ở 0,5 m → `validation.py aba`. Các mức mở rộng và số lần lặp do nhóm thống nhất trước khi đo.
- [ ] 2. Phiên capture có RealSense, ba khoảng cách đo bằng thước → `depth_report.py`
- [ ] 3. Xác nhận cờ Low Battery nối đến đâu; ghi cờ vào log
- [ ] 4. Hiệu chuẩn camera, shadow stage, `verify_fa_shadow_log` PASS
- [ ] 5. Video và ảnh bay thử (có lab đồng ý)
- [ ] 7. Cập nhật README, xin lab đồng ý, push
