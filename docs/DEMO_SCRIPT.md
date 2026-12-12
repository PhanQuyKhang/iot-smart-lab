# Kịch bản quay demo Zenlab (chỉ hành động)

Ký hiệu: **[M]** = quay màn hình laptop, **[P]** = quay phần cứng bằng điện thoại, **[M+P]** = cả hai.
"Giữ N s" = đứng yên N giây cho người xem đọc kịp. Mọi tên nút, tab, nhãn trong bảng lấy đúng theo giao diện hiện tại.

## 0. Tóm tắt thời lượng

| Nhóm | Cảnh | Thời lượng | Ghi chú |
|---|---|---:|---|
| **A · Bắt buộc** | S0 Mở đầu | 0:25 | |
| | S1 Status | 0:35 | T08, T15 |
| | S2 Overview | 0:40 | T06, T09, T10 |
| | S3 Controls trên web | 1:00 | T08, T10 |
| | S4 Điều khiển từ CoreIOT và web Node 2 | 0:50 | T07, T11 |
| | S5 Cảnh báo ẩm khi Normal | 1:40 | T12, T13, N06 |
| | S6 Armed và xâm nhập | 2:10 | T09, T12, T13, N06 |
| | S7 Cảnh báo ẩm khi Armed | 0:50 | T12, T13 |
| | S8 Rút DHT20 | 0:40 | T06 |
| | S9 Tắt router | 1:00 | T06 |
| | **Tổng nhóm A** | **9:50** | |
| **B · Nếu còn thời gian** | S10 Event log chi tiết | 1:00 | N06 |
| | S11 Safety limits | 0:40 | T07 |
| | S12 Rút camera | 0:35 | T09 |
| | S13 Tắt gateway | 0:45 | T06, T07 |

Nếu gộp nhóm B thì video khoảng 12:50, vượt mức 5–10 phút khuyến nghị. Có thể nộp nhóm B thành video thứ hai.

## 1. Chuẩn bị trước khi quay

### 1.1. Phần mềm và cấu hình
- [ ] Dùng `gateway/config.yaml` (không dùng `config.demo.yaml`) với `coreiot.enabled: true`, `vision.simulation: false`.
- [ ] Mosquitto đang chạy. Gateway chạy: `.venv\Scripts\python -m gateway.main --config gateway/config.yaml`.
- [ ] CoreIOT: rule chain "Smart Lab alerts" là root chain, dashboard đã import, 3 thiết bị con hiện Active.
- [ ] Gửi thử một email cảnh báo và xác nhận đến hộp thư trước khi quay.
- [ ] Hai board cùng `WIFI_CHANNEL` với router, `NODE1_MAC` đúng, `RELAY_WIRING_CONFIRMED 1` (GPIO 4, 5, 6, 7).

### 1.2. Trạng thái xuất phát (kiểm tra ngay trước mỗi lần quay)
| Mục | Giá trị |
|---|---|
| Web Zenlab, thẻ Security | **Disarmed** |
| Cả 4 relay | OFF |
| Cảnh báo cũ | Đã bấm Silence alarm, đã xóa alarm trên CoreIOT |
| Event log | Để nguyên, không xóa (có dữ liệu cũ là bình thường) |
| Độ ẩm, nhiệt độ | Dưới ngưỡng: nhiệt < 30 °C, ẩm < 75% |
| Camera | Hiện ảnh trực tiếp, không còn người trong khung |

### 1.3. Màn hình và trình duyệt
Mở sẵn các tab theo thứ tự này, đặt zoom 110–125%, ẩn thanh bookmark:
1. `http://127.0.0.1:8000` (Zenlab, đang ở tab Overview)
2. CoreIOT: trang **Dashboard**
3. CoreIOT: trang **Alarms**
4. CoreIOT: trang **Devices** (3 thiết bị con)
5. Hộp thư Gmail (mở sẵn, chưa có email mới)
6. `http://<IP Node 2>` (web nhúng, đã đăng nhập)

Điện thoại [P]: cố định trên giá, khung hình có đủ Node 1 (LED RGB), 4 relay/đèn tải, DHT20. Kiểm tra đèn CH4 nhìn rõ.

### 1.4. Dụng cụ tạo sự cố
- **Ẩm:** thổi hơi vào DHT20 từ khoảng 3 cm. Độ ẩm lên trên 80% sau vài giây.
- **Nóng (nếu cần):** máy sấy tóc ở mức thấp, cách DHT20 trên 20 cm. Không áp sát.
- **Người:** một người bước vào vùng camera và đứng yên.

### 1.5. Quay thử một lần
Chạy hết nhóm A, không quay chính thức. Ghi lại cảnh nào không ra kết quả mong đợi và xử lý trước.

---

## 2. Nhóm A: cảnh bắt buộc

### S0 · Mở đầu (0:25)
| # | Thiết bị | Hành động | Cần thấy trên hình | Giữ |
|---|---|---|---|---:|
| 1 | [P] | Quay toàn cảnh bàn: Node 1, Node 2, laptop, router, camera, 4 tải | Đủ thiết bị | 5 s |
| 2 | [M] | Hiện sơ đồ kiến trúc (hình mermaid trong `docs/PROJECT_PROPOSAL.md`) | Sơ đồ rõ | 8 s |
| 3 | [M] | Chuyển sang tab Zenlab, đang ở **Overview** | Tiêu đề **Zenlab**, 4 thẻ số liệu, camera | 5 s |

### S1 · Status: hệ thống đã kết nối (0:35) · T08, T15
| # | Thiết bị | Hành động | Cần thấy | Giữ |
|---|---|---|---|---:|
| 1 | [M] | Bấm tab **Status** | Cột Status của 6 dòng: Gateway, MQTT broker, CoreIOT, Node 1 (Sensor), Node 2 (Relay), Camera. Tất cả **Online**, chấm xanh. Cột Last seen: **now** | 5 s |
| 2 | [M] | Rê chuột chậm từ dòng đầu đến dòng cuối | Trỏ chuột đi qua từng dòng | 5 s |
| 3 | [M] | Chuyển sang tab CoreIOT **Devices** | 3 thiết bị con `env_sensor`, `relay_controller`, `vision_ai` ở trạng thái Active | 6 s |
| 4 | [M] | Mở nhanh `env_sensor`, chọn tab **Latest telemetry** | Nhiệt độ, độ ẩm có giá trị mới | 5 s |
| 5 | [M] | Quay lại tab Zenlab | | |

### S2 · Overview: giám sát (0:40) · T06, T09, T10
| # | Thiết bị | Hành động | Cần thấy | Giữ |
|---|---|---|---|---:|
| 1 | [M] | Bấm tab **Overview** | 4 thẻ: **Temperature**, **Humidity**, **People in view**, **Security** (Disarmed, "No alerts"). Thẻ Temperature và Humidity ghi **Live** | 4 s |
| 2 | [M] | Trỏ chuột vào số nhiệt độ, đợi nó đổi (mỗi 2 s) | Số đổi ít nhất một lần | 6 s |
| 3 | [P] | Quay LED RGB của Node 1 | Màu LED hiện rõ | 4 s |
| 4 | [M] | Trỏ chuột xuống khung **Live camera** | Ảnh trực tiếp, người trong khung có **khung bounding box** | 5 s |
| 5 | [P+M] | Một người bước vào khung camera | Thẻ **People in view** tăng lên 1, khung hộp xuất hiện quanh người | 6 s |
| 6 | | Người đó bước ra | Thẻ trở về 0 | 3 s |
| 7 | [M] | Chuyển sang tab CoreIOT **Dashboard** | Biểu đồ nhiệt/ẩm và 4 công tắc relay, cùng số liệu với Zenlab | 8 s |

### S3 · Controls: điều khiển trên web local (1:00) · T08, T10
| # | Thiết bị | Hành động | Cần thấy | Giữ |
|---|---|---|---|---:|
| 1 | [M] | Quay lại Zenlab, bấm tab **Controls** | 4 hàng: **Fan**, **Room light**, **Dehumidifier**, **Alarm light**, mỗi hàng có nút **ON** và **OFF** và dòng lý do nhỏ bên dưới tên. Phía dưới là nút **Arm**, **Disarm**, **Silence alarm** | 4 s |
| 2 | [M+P] | Bấm **ON** ở hàng **Room light** | Dòng trạng thái dưới thanh tab hiện "Sent, waiting for relay…" rồi **"Done: …"**. Đèn phòng (CH2) sáng trên [P]. Hàng Room light ghi **ON** | 6 s |
| 3 | [M+P] | Bấm **OFF** ở hàng **Room light** | "Done". Đèn tắt | 5 s |
| 4 | [M+P] | Bấm **ON** ở hàng **Fan** | Quạt (CH1) quay trên [P]. Dòng lý do đổi | 6 s |
| 5 | [M+P] | Bấm **OFF** ở hàng **Fan** | Quạt dừng | 5 s |
| 6 | [M] | Rê chuột qua dòng cuối tab (dòng `H= C= F=`) | Dòng trạng thái luật quạt | 3 s |
| 7 | [M] | Bấm tab **Event log**, nhìn bảng | Có các dòng **Command sent** và **Command result** vừa tạo | 5 s |

### S4 · Điều khiển từ CoreIOT và web Node 2 (0:50) · T07, T11
| # | Thiết bị | Hành động | Cần thấy | Giữ |
|---|---|---|---|---:|
| 1 | [M+P] | Chuyển sang tab CoreIOT **Dashboard**. Bấm công tắc relay **Room light** sang ON | Đèn CH2 sáng trên [P] | 6 s |
| 2 | [M] | Quay lại tab Zenlab, bấm **Controls** | Hàng **Room light** tự đổi sang **ON** (web cập nhật mỗi giây) | 4 s |
| 3 | [M+P] | Quay lại CoreIOT, tắt công tắc **Room light** | Đèn tắt | 5 s |
| 4 | [M+P] | Chuyển sang tab web Node 2, bấm bật **Room light** | Đèn sáng. Trạng thái trên web Node 2 cập nhật | 6 s |
| 5 | [M] | Quay lại Zenlab, tab **Controls** | Hàng Room light đồng bộ **ON**. Nếu thiết lập có "Relay changed manually" thì thấy ở Event log | 4 s |
| 6 | [M+P] | Tắt đèn bằng nút **OFF** trên Zenlab | Đèn tắt. Mọi relay về OFF trước khi sang cảnh tiếp | 4 s |

### S5 · Cảnh báo ẩm khi Normal (1:40) · T12, T13, N06
Trạng thái đầu: Disarmed, Security ghi "No alerts".
| # | Thiết bị | Hành động | Cần thấy | Giữ |
|---|---|---|---|---:|
| 1 | [M] | Mở tab Zenlab **Overview**. Đặt cửa sổ CoreIOT **Alarms** bên cạnh nếu màn hình đủ rộng | Thẻ **Humidity** và **Security** ở khung hình | 2 s |
| 2 | [P] | Thổi hơi vào DHT20 liên tục 5–10 s | Độ ẩm tăng vọt | |
| 3 | [M] | Đợi độ ẩm vượt 80% | Thẻ **Humidity** hiện giá trị trên 80. Thẻ **Security** đổi dòng nhỏ thành **"Temperature/humidity alert"** | 5 s |
| 4 | [P] | Quay đèn CH3 (hút ẩm) | CH3 **tự bật** | 4 s |
| 5 | [M] | Bấm tab **Controls** | Hàng **Dehumidifier** ghi **ON** và có chữ **LOCKED (safety)** ở dòng lý do. Nút **OFF** của hàng này **mờ, không bấm được** | 6 s |
| 6 | [M] | Rê chuột lên nút OFF mờ và bấm thử | Không có phản ứng | 3 s |
| 7 | [M] | Bấm tab **Event log** | Dòng mới nhất: **Temp/humidity alarm**, cột Image có link **View**, cột Details có `temperature`, `humidity` | 4 s |
| 8 | [M] | Bấm **View** | Ảnh chụp căn phòng mở ở tab mới. Đóng tab | 5 s |
| 9 | [M] | Chuyển tab CoreIOT **Alarms** (bấm làm mới nếu cần) | Alarm mới, mức **WARNING**, tên EnvironmentWarning | 6 s |
| 10 | [M] | Chuyển tab Gmail, làm mới | Email mới, tiêu đề **Smart Lab: high temperature or humidity** | 6 s |
| 11 | [M] | Mở email | Nội dung có nhiệt độ và độ ẩm | 5 s |
| 12 | [P] | Ngừng thổi, đợi độ ẩm xuống dưới 75% | | |
| 13 | [M] | Quay lại Zenlab **Overview** | Thẻ Security về **"No alerts"** | 4 s |
| 14 | [P+M] | Nhìn lại CH3 và tab **Controls** | CH3 **nhả**. Nút **OFF** hoạt động lại. Hàng Dehumidifier hết **LOCKED** | 5 s |
| 15 | [M] | Tab **Event log** | Thêm dòng **Temp/humidity normal** | 4 s |
| 16 | [M] | CoreIOT **Alarms** | Alarm WARNING chuyển sang **Cleared** | 5 s |

### S6 · Armed và xâm nhập (2:10) · T09, T12, T13, N06
Trạng thái đầu: Disarmed, không người trong khung, CH4 tắt.
| # | Thiết bị | Hành động | Cần thấy | Giữ |
|---|---|---|---|---:|
| 1 | [M] | Tab Zenlab **Controls**, nhìn lại nút **Arm** | Thẻ Security trên Overview đang **Disarmed** | 3 s |
| 2 | [M] | Bấm **Arm** | Dòng trạng thái "Updated". Chuyển sang tab **Overview** | 2 s |
| 3 | [M] | Chờ 15 s | Thẻ **Security** đếm **"Arming… 15s"** giảm dần đến 1, rồi chuyển **Armed** | 15 s |
| 4 | [M] | Mở tab **Event log** | Hai dòng mới: **Arming** và **Armed** | 4 s |
| 5 | [M] | Quay lại tab **Overview** | | 2 s |
| 6 | [P+M] | Người bước vào vùng camera, đứng yên | Khung bounding box quanh người, thẻ **People in view** ≥ 1 | |
| 7 | [M] | Đợi hơn 2 s | Thẻ Security đổi dòng nhỏ thành **"Intrusion detected"** | 4 s |
| 8 | [P] | Quay CH4 | **Đèn báo động CH4 sáng** | 4 s |
| 9 | [M] | Bấm tab **Controls** | Hàng **Alarm light** ghi **ON** | 4 s |
| 10 | [M] | Bấm tab **Event log** | Dòng **Intrusion**, cột Image có link **View**, cột Details có `people_count` và `armed: true` | 4 s |
| 11 | [M] | Bấm **View** | Ảnh có khung hộp quanh người. Đóng tab | 5 s |
| 12 | [M] | CoreIOT **Alarms** | Alarm **Intrusion**, mức **CRITICAL** | 6 s |
| 13 | [M] | Gmail, làm mới | Email **URGENT: intrusion in Smart Lab**, nội dung "A person was detected while the room was armed." | 6 s |
| 14 | [M] | Quay lại Zenlab, tab **Controls**, bấm **Silence alarm** | Dòng trạng thái "Updated". Đèn CH4 **tắt** trên [P]. Thẻ Security vẫn **Armed** | 6 s |
| 15 | [M] | Tab **Event log** | Dòng **Alarm silenced** | 4 s |
| 16 | [P+M] | Người vẫn đứng trong khung thêm 5 s | **Không có** dòng Intrusion thứ hai, chứng minh không báo lặp | 6 s |
| 17 | [P+M] | Người bước ra khỏi khung, đợi 3 s, rồi bước vào lại | Một dòng **Intrusion** mới được ghi và CH4 sáng lại | 8 s |
| 18 | [M] | Bấm **Silence alarm** lần nữa | CH4 tắt | 4 s |

Giữ nguyên trạng thái **Armed** để quay S7.

### S7 · Cảnh báo ẩm khi Armed (0:50) · T12, T13
| # | Thiết bị | Hành động | Cần thấy | Giữ |
|---|---|---|---|---:|
| 1 | [M] | Tab **Overview**, thẻ Security đang **Armed** | | 2 s |
| 2 | [P] | Thổi vào DHT20 làm độ ẩm trên 80% | CH3 tự bật | 8 s |
| 3 | [M] | CoreIOT **Alarms** | Alarm mới mức **CRITICAL** (EnvironmentCritical), khác với WARNING ở S5 | 6 s |
| 4 | [M] | Gmail, làm mới | Email **URGENT: Smart Lab overheating while unattended**, nội dung "The room is armed, nobody is there." | 6 s |
| 5 | [P] | Ngừng thổi, đợi ẩm xuống dưới 75% | Alarm tự xóa | |
| 6 | [M] | Tab Zenlab **Controls**, bấm **Disarm** | Thẻ Security về **Disarmed**. Dòng trạng thái "Updated" | 5 s |
| 7 | [M] | Tab **Event log** | Dòng **Disarmed** | 4 s |

### S8 · Rút DHT20 (0:40) · T06
| # | Thiết bị | Hành động | Cần thấy | Giữ |
|---|---|---|---|---:|
| 1 | [M] | Tab **Status** | Node 1 (Sensor) **Online** | 3 s |
| 2 | [P] | Rút dây DHT20 khỏi Node 1 | | |
| 3 | [M] | Giữ tab **Status** | Sau vài giây, dòng **Node 1 (Sensor)** chuyển **Offline**, chấm đỏ, cột Last seen đếm lên ("5 s ago") | 5 s |
| 4 | [M] | Tab **Overview** | Thẻ **Temperature** và **Humidity** mờ, số `—`, dòng chữ **"Node 1 offline"** | 4 s |
| 5 | [P] | Đợi đủ 10 s kể từ lúc rút | **CH1 và CH3 tự bật** | 5 s |
| 6 | [M] | Tab **Controls** | Hàng **Fan** và **Dehumidifier** ghi **ON** kèm **LOCKED (safety)** và lý do sensor mất dữ liệu | 6 s |
| 7 | [P] | Cắm lại DHT20 | | |
| 8 | [M+P] | Đợi 10–15 s | Node 1 về **Online**, thẻ Temperature và Humidity có số trở lại, CH1 và CH3 nhả | 6 s |

### S9 · Tắt router (1:00) · T06
Kiểm tra trước: hai board cùng kênh Wi-Fi cố định.
| # | Thiết bị | Hành động | Cần thấy | Giữ |
|---|---|---|---|---:|
| 1 | [M] | Tab **Status**, tất cả Online | | 3 s |
| 2 | [P] | Rút nguồn router. Quay rõ thao tác rút | Đèn router tắt | 3 s |
| 3 | [M] | Giữ tab **Status** | **MQTT broker** vẫn Online (Mosquitto trên chính laptop). **Node 1** chuyển Offline, **Node 2** chuyển Offline (mất đường MQTT). **CoreIOT** chuyển Offline | 8 s |
| 4 | [P] | Thổi vào DHT20 để ẩm trên 80% | **CH3 vẫn tự bật** dù không còn Wi-Fi. Đây là bằng chứng ESP-NOW hoạt động độc lập | 8 s |
| 5 | [P] | Ngừng thổi, đợi ẩm xuống dưới 75% | CH3 nhả | 6 s |
| 6 | [P] | Cắm lại nguồn router | | |
| 7 | [M] | Đợi 30–60 s, giữ tab **Status** | Node 1, Node 2, CoreIOT lần lượt về **Online** | 8 s |
| 8 | [M] | Tab **Overview** | Số liệu mới trở lại, thẻ **Live** | 4 s |

---

## 3. Nhóm B: nếu còn thời gian

### S10 · Event log chi tiết (1:00) · N06
| # | Hành động | Cần thấy | Giữ |
|---|---|---|---|
| 1 | Bấm tab **Event log** | Bảng với cột Time, Event, Details, Image. Dưới cùng là thanh phân trang `‹ 1 2 … ›` kèm tổng số sự kiện | 4 s |
| 2 | Bấm dropdown **Type**, cuộn qua danh sách | 18 loại (Intrusion, Armed, Disarmed, Alarm silenced, Temp/humidity alarm, Command sent, …) | 5 s |
| 3 | Chọn **Intrusion** | Bảng tự lọc ngay. Tổng số sự kiện đổi. Về trang 1 | 5 s |
| 4 | Bấm **View** ở một dòng | Ảnh mở ở tab mới. Đóng | 5 s |
| 5 | Chọn **All events** | Bảng đầy đủ | 3 s |
| 6 | Bấm ô **From**, chọn ngày hôm nay lúc 00:00 | Lịch tối hiện ra | 4 s |
| 7 | Bấm ô **To**, chọn giờ hiện tại, bấm **Filter** | Chỉ hiện sự kiện trong khoảng. Tổng số đổi | 5 s |
| 8 | Xóa From và To, bấm **Filter** | Về đầy đủ | 3 s |
| 9 | Nếu có từ 51 sự kiện trở lên: bấm số **2** ở thanh phân trang, rồi `‹` | Chuyển trang, trang hiện tại được tô màu | 6 s |
| 10 | Bấm **F5** | Trang tải lại nhưng vẫn ở tab **Event log** (URL có `#log`) | 4 s |

### S11 · Safety limits (0:40) · T07
Cảnh này chỉ quay sau khi đã kiểm chứng trên mạch rằng Node 2 lưu và áp dụng ngưỡng.
| # | Hành động | Cần thấy | Giữ |
|---|---|---|---|
| 1 | Bấm tab **Safety limits** | 4 ô: Temp. on above, Temp. off below, Humidity on above, Humidity off below. Dòng "Revision N · Storage OK" | 5 s |
| 2 | Đổi **Humidity on above** từ 80 sang 70 | | 3 s |
| 3 | Bấm **Save** | Thanh trạng thái "Sent, waiting for relay…" rồi **Done**. Revision tăng thêm 1 | 6 s |
| 4 | Thổi vào DHT20 để ẩm vượt 70% | CH3 bật ở mức 70% thay vì 80% | 8 s |
| 5 | **Khôi phục:** đổi lại 80, bấm **Save** | Revision tăng thêm 1, ghi chú rằng ngưỡng đã trả về mặc định | 6 s |

Lưu ý: hạ ngưỡng chỉ đổi bảo vệ của Node 2. Gateway và CoreIOT vẫn dùng ngưỡng 32 °C và 80%.

### S12 · Rút camera (0:35) · T09
| # | Hành động | Cần thấy | Giữ |
|---|---|---|---|
| 1 | Tab **Overview** | Camera đang hiện ảnh | 3 s |
| 2 | Rút cáp USB camera [P] | | |
| 3 | Đợi 3–5 s | Khung **Live camera** thay ảnh bằng biểu tượng camera gạch chéo, chữ **Camera offline**. Thẻ **People in view** mờ, ghi **"Camera offline"** | 6 s |
| 4 | Tab **Status** | Dòng **Camera** chuyển **Offline** | 4 s |
| 5 | Tab **Event log** | Dòng **Camera unavailable** | 4 s |
| 6 | Cắm lại camera, đợi hồi phục | Ảnh trở lại, thẻ People về số thật | 8 s |

### S13 · Tắt gateway (0:45) · T06, T07
| # | Hành động | Cần thấy | Giữ |
|---|---|---|---|
| 1 | Tab **Status**, tất cả Online | | 3 s |
| 2 | Dừng gateway (Ctrl+C trong cửa sổ gateway) | Trang Zenlab báo lỗi đỏ ở header "Cannot reach gateway" | 5 s |
| 3 | [P] Thổi vào DHT20 để ẩm vượt 80% | CH3 **vẫn tự bật** | 8 s |
| 4 | Mở web Node 2 trên điện thoại | Thấy số đo và trạng thái relay, bật/tắt được CH2 | 8 s |
| 5 | Khởi động lại gateway, tải lại trang Zenlab | Status về Online, có dữ liệu mới | 8 s |

---

## 4. Bằng chứng cho báo cáo (chụp ngay trong lúc quay)

| Mã | Ảnh nên chụp |
|---|---|
| T06 | Status tất cả Online (S1), CH3 tự bật khi tắt router (S9), CH1/CH3 ép bật khi rút DHT20 (S8) |
| T07 | Web Node 2 điều khiển relay (S4) |
| T08, T15 | Status (S1), 3 thiết bị con trên CoreIOT (S1) |
| T09 | Khung bounding box (S2), ảnh Intrusion (S6) |
| T10 | Các tab Overview, Controls, Status, Event log |
| T11 | Dashboard CoreIOT điều khiển relay (S4) |
| T12 | Alarm WARNING (S5) và CRITICAL (S7) trên CoreIOT |
| T13 | 3 email: ẩm Normal, xâm nhập, ẩm khi Armed |
| N06 | Event log có ảnh và bộ lọc (S5, S6, S10) |

## 5. Sau khi quay
- [ ] Đưa trạng thái về xuất phát (Disarmed, mọi relay OFF, đã xóa alarm trên CoreIOT).
- [ ] Nếu đã hạ ngưỡng ở S11, kiểm tra đã về 80 và Revision đã tăng.
- [ ] Ghi link video vào báo cáo.

## 6. Việc phải kiểm chứng trước khi quay
1. **CoreIOT và email:** README ghi chưa chạy trên CoreIOT. Tiêu đề email trong rule chain vẫn ghi "Smart Lab".
2. **Web nhúng Node 2:** README ghi chưa kiểm tra.
3. **Tắt router:** chưa có ghi chép đã thử. Cần cùng kênh Wi-Fi cố định.
4. **Lưu ngưỡng NVS** (S11): README ghi chưa kiểm tra.
5. **Dòng lý do LOCKED:** nhãn lý do chính xác trong Controls lấy từ firmware, cần xem trên mạch thật.
