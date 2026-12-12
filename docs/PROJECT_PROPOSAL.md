# ĐỀ XUẤT ĐỀ TÀI ĐỒ ÁN MÔN HỌC — INTERNET OF THINGS (IoT)

> **Học kỳ 261 (2026–2027)** · Trường ĐH Bách Khoa TP.HCM (HCMUT) · GV: **TS. Nguyễn Hòa Hưng**

---

## 1. Thông tin chung

- **Tên đề tài (Tiếng Việt):** Hệ thống Giám sát Môi trường, An ninh và Điều khiển cho Phòng Lab Thông Minh tích hợp IoT Gateway và Edge Vision AI
- **Tên đề tài (Tiếng Anh):** *Smart Lab Environmental and Security Monitoring and Control System with Local IoT Gateway and Edge Vision AI*
- **Mô hình kết nối:** IoT Gateway. Thiết bị kết nối tới Gateway trên laptop, Gateway đồng bộ với CoreIOT.
- **Nền tảng bắt buộc:** CoreIOT và board ESP32-S3 (YoloUNO).
- **Ý tưởng chính:** phòng lab có hai chế độ, **Bình thường** và **Canh gác (Armed)**; cùng một sự cố được phản ứng khác nhau theo chế độ.
- **Phạm vi bản demo:** cảm biến hai luồng, relay ON/OFF có bảo vệ tại chỗ, Gateway điều khiển quạt theo nhiệt độ và mức tăng số người được xác nhận đủ lâu, camera phát hiện người khi Armed, RuleChain cảnh báo theo chế độ và lịch sử sự kiện có ảnh. Lịch hoạt động, vùng cấm và tự điều khiển đèn theo người chưa thuộc phần bắt buộc.

## 2. Bài toán

Phòng lab hoặc phòng server nhỏ cần:
1. **Bảo vệ thiết bị:** phát hiện nhiệt độ, độ ẩm cao và xử lý ngay, kể cả khi mất mạng.
2. **An ninh:** phát hiện người trong vùng camera quan sát khi người dùng bật chế độ **Armed**, lưu ảnh và cảnh báo, không gửi video lên cloud. Armed là trạng thái phần mềm do người dùng bật/tắt; hệ thống không có cảm biến khóa cửa.
3. **Giám sát và điều khiển** tại chỗ và từ xa.

### 2.1. Hai chế độ của phòng

| Tình huống | Bình thường | Canh gác (Armed) |
|---|---|---|
| Camera thấy người | Đếm/hiển thị; kết hợp nhiệt độ để bật quạt sớm khi phòng đông lên đủ lâu | **Xâm nhập:** bật đèn báo động, chụp ảnh, email; luật làm mát vẫn hoạt động độc lập |
| Nóng hoặc ẩm vượt ngưỡng | Alarm mức WARNING, email thường | Alarm mức **CRITICAL**, email khẩn vì không có người xử lý |
| Quạt tự động, bảo vệ nhiệt/ẩm | Hoạt động | Hoạt động |

Người dùng bật/tắt Armed trên web local hoặc dashboard CoreIOT. Sau khi bật có **15 s đếm ngược** để rời phòng. Gateway khởi động ở chế độ Bình thường.

## 3. Phần cứng

| STT | Thiết bị | SL | Vai trò |
|---:|---|---:|---|
| 1 | YoloUNO (ESP32-S3) + DHT20 | 1 | **Node 1:** đo nhiệt/ẩm mỗi 2 s, hiển thị LED RGB, gửi qua MQTT và ESP-NOW |
| 2 | Mạch YD-ESP32-C3-4IN4OUT (4 relay, ESP32-C3) | 1 | **Node 2:** CH1 quạt, CH2 đèn phòng, CH3 thiết bị hút ẩm, CH4 đèn báo động; bảo vệ tại chỗ; web nhúng |
| 3 | Laptop có camera | 1 | **Gateway:** Mosquitto, Python Gateway, AI, web app, lưu sự kiện |
| 4 | Router Wi-Fi 2.4 GHz, kênh cố định | 1 | Mạng nội bộ |
| 5 | Nguồn, cáp, tải demo điện áp thấp | 1 bộ | Quạt DC và đèn mô phỏng |

Khi mượn mạch cần xác minh chip, GPIO relay, mức kích và điện áp nguồn; kiểm tra SDA/SCL/NeoPixel đúng phiên bản YoloUNO. Dùng tải điện áp thấp với nguồn phù hợp, không dùng điện lưới. CH3 có thể dùng đèn đại diện máy hút ẩm trong demo, cần ghi rõ và xác nhận với GV. Relay chỉ đóng/ngắt ON/OFF, không tăng/giảm tốc độ quạt hay điều chỉnh độ sáng.

## 4. Kiến trúc và luồng dữ liệu

```mermaid
flowchart LR
    N1["Node 1: YoloUNO + DHT20"] -- "ESP-NOW (T06)" --> N2["Node 2: 4 relay<br/>Bảo vệ tại chỗ + Web (T07)"]
    N1 -- "Wi-Fi / MQTT: nhiệt-ẩm" --> BR
    N2 <-->|Wi-Fi / MQTT: lệnh và trạng thái| BR
    BR["Mosquitto trên laptop"] <--> GW
    GW["Laptop Gateway (T08)<br/>AI camera (T09)<br/>Web app + sự kiện (T10, N06)"]
    GW <-->|Internet / Gateway MQTT API T15| CI["CoreIOT<br/>Dashboard (T11)<br/>RuleChain (T12)<br/>Email (T13)"]
```

Tên topic và định dạng bản tin: xem [INTERFACE.md](INTERFACE.md). Thiết bị con trên CoreIOT: `env_sensor`, `relay_controller`, `vision_ai`.

- Node 1 gửi trực tiếp lên broker laptop; Node 2 không publish lại vào topic telemetry của `env_sensor`. Trạng thái `relay_controller` có thể kèm số đo gần nhất để chẩn đoán, luôn đi cùng tuổi mẫu/cờ stale, không coi là mẫu môi trường mới.
- Mosquitto phân phối tin nhắn MQTT, không quyết định bật/tắt thiết bị. Python Gateway nối broker local với CoreIOT; hai board không kết nối trực tiếp cloud.
- Camera được xử lý trên laptop bằng YOLO/OpenVINO; chỉ số người/sự kiện được gửi lên CoreIOT. Video và snapshot phục vụ web local.

### 4.1. Ai quyết định điều gì

| Thành phần | Trách nhiệm |
|---|---|
| **Node 2** | Quyết định cuối cùng cho relay. Bảo vệ nhiệt/ẩm luôn có hiệu lực, kể cả khi đang kết nối; từ chối lệnh OFF của kênh đang bị khóa |
| **CoreIOT** | Giám sát, điều khiển từ xa; RuleChain xét sự cố cùng chế độ phòng để đặt mức alarm và gửi email. Không tự điều khiển quạt |
| **Gateway** | Giữ chế độ phòng; tự động bật/tắt quạt; chuyển dữ liệu và lệnh; phát hiện xâm nhập khi Armed và yêu cầu bật CH4 |
| **Web local, web Node 2** | Xem trạng thái, gửi yêu cầu thủ công; không chứa luật tự động |

**Quạt tự động (tiện nghi):** Gateway kết hợp hai nhu cầu làm mát độc lập: nhiệt độ cao và phòng đông lên khi đã đủ ấm. Nhu cầu tổng là **nhiệt độ HOẶC đông người**, không phải hai bộ luật cùng gửi ON/OFF. Chỉ yêu cầu OFF khi cả hai nhu cầu đều đã hết, dữ liệu cần thiết còn hợp lệ và đã đủ thời gian chạy tối thiểu. Chi tiết ở mục 4.1.1; luật chạy trên laptop nên vẫn hoạt động khi mất Internet nếu LAN còn hoạt động.

**Ngưỡng bảo vệ mặc định:** quạt bật khi > 32°C, nhả khi < 30°C; hút ẩm bật khi > 80%, nhả khi < 75%. Người quản trị có thể đổi bốn ngưỡng trên web Node 2 hoặc qua RPC `setSafetyConfig` đi qua Gateway. Node 2 kiểm tra khoảng hợp lệ và phiên bản cấu hình, lưu NVS trước khi áp dụng, khởi động lại vẫn nhớ. Thay đổi này không sửa ngưỡng LED YoloUNO hay RuleChain CoreIOT. Nếu quá 10 s không nhận số đo hợp lệ (kể cả lúc khởi động), CH1 và CH3 được ép ON; trước khi có mẫu đầu tiên, đầu ra khởi tạo OFF.

**Nhả bảo vệ** nghĩa là ngừng ép ON, không nhất thiết tắt đầu ra nếu vẫn có yêu cầu ON. Trong khoảng giữa ngưỡng bật và nhả, giữ trạng thái khóa trước đó để tránh đóng/ngắt liên tục. Ngưỡng và chính sách mất cảm biến là cấu hình demo cho tải điện áp thấp, phải đánh giá lại nếu dùng thiết bị hút ẩm thật.

| Khóa bảo vệ CH1/CH3 | Yêu cầu điều khiển | Đầu ra cuối cùng |
|---|---|---|
| Đang khóa | OFF | ON; phản hồi không thể tắt do bảo vệ |
| Đang khóa | ON | ON |
| Không khóa, số đo hợp lệ | ON hoặc OFF | Theo yêu cầu mới được chấp nhận |

- Lệnh từ CoreIOT, web local và web nhúng đều đi qua cùng bộ phân xử trên Node 2. Trạng thái dashboard phải dựa trên phản hồi/trạng thái đầu ra, không coi bấm nút là đã thực thi.
- **Điều khiển thủ công:** không có chế độ Auto/Manual riêng. Lệnh tay hợp lệ có hiệu lực đến lần chuyển trạng thái tiếp theo của nhu cầu làm mát tổng hợp ở mục 4.1.1; không bị ghi đè ở mỗi mẫu/frame. Không giao diện nào được tắt kênh đang bị khóa bảo vệ. Lệnh tay trên web Node 2 cần được báo về Gateway cùng nguồn/ID để Gateway nhận biết đây là thay đổi có chủ ý; giao thức hiện tại chưa đủ metadata cho phần này.
- **Lệnh trễ/trùng:** relay cấp token thời hạn bằng đồng hồ riêng; lệnh và cấu hình phải có token còn hiệu lực cùng command ID. Gateway kiểm tra độ mới trạng thái, thêm các trường này và chuyển tiếp kết quả/lý do. Không so uptime giữa board với giờ laptop. Cơ chế giới hạn độ trễ sau khi Gateway chuyển lệnh, không xác định tuổi phép tính cloud ban đầu. Chi tiết cửa sổ thời gian, cache chống trùng và giới hạn packet v1 tại [INTERFACE.md](INTERFACE.md).
- Gateway tạo sự kiện xâm nhập sau xác nhận, yêu cầu bật CH4 và gửi sự kiện lên CoreIOT. Có nút xác nhận/tắt đèn báo động; nếu người vẫn hiện diện thì không phát lại sự kiện/email mỗi frame. Chỉ kích hoạt lại khi điều kiện đã kết thúc rồi xuất hiện trở lại hoặc người dùng bắt đầu phiên Armed mới.

#### 4.1.1. Luật quạt theo nhiệt độ và số người — thiết kế cần triển khai

Các giá trị dưới đây là **mặc định đề xuất cho demo**, cần hiệu chỉnh bằng video/phần cứng. Đây là luật tiện nghi trên Gateway, không thay đổi firmware/ngưỡng bảo vệ Node 2. Không thêm màn hình chỉnh ngưỡng Gateway cho người dùng trong giai đoạn này; chỉ relay có cấu hình bảo vệ do người quản trị thay đổi.

| Tham số | Mặc định | Ý nghĩa |
|---|---:|---|
| `hot_on` / `hot_off` | > 30°C / < 28°C | Hysteresis cho nhu cầu làm mát do nhiệt độ |
| `crowd_temperature_on` / `crowd_temperature_off` | > 28°C / < 27°C | Chỉ làm mát sớm do đông người khi phòng đủ ấm; có ngưỡng nhả riêng |
| `people_increase_on` / `people_increase_off` | +3 / +1 người | Mức tăng so với số người nền, không phải mặc định phòng có 3 người là đông |
| `baseline_window` | 30 s | Khoảng lịch sử để xác định số người nền |
| `crowd_confirm` | 60 s liên tục | Cả số người tăng đủ mức VÀ nhiệt độ đủ ấm phải cùng đúng |
| `crowd_release` | 60 s liên tục | Xác nhận giảm người hoặc phòng đã mát để nhả nhu cầu đông người |
| `minimum_auto_on` | 120 s | Thời gian chạy tối thiểu trước yêu cầu OFF tự động |
| `temperature_max_age` / `camera_max_age` | 6 s / 3 s | Tuổi tối đa của dữ liệu dùng cho quyết định Gateway |

**Đầu vào và mốc so sánh số người:**

1. AI cung cấp số người trong vùng quan sát, không suy diễn tổng số người toàn phòng nếu camera có góc khuất. Tổng hợp một giá trị mỗi giây và lấy median của 3 giá trị một giây mới nhất để giảm nhấp nháy; số 0 hợp lệ khác với camera lỗi. Một cửa sổ 1s không có kết quả mới là dữ liệu thiếu, không nhân bản frame cũ để lấp vào: ngắt chuỗi xác nhận/nhả chưa hoàn tất, không gán số người 0. Sau hơn 3s không có cập nhật thì đánh dấu camera mất dữ liệu.
2. Khi khởi động hoặc sau camera mất dữ liệu mà chưa có C ACTIVE, cần 30 cửa sổ 1s liên tiếp hợp lệ trước khi phát hiện mức tăng. Trong lúc khởi tạo, luật nhiệt độ và bảo vệ relay vẫn hoạt động.
3. Khi chưa có đợt tăng, số người nền `N0` là median của 30 giá trị một giây hợp lệ **trước** giá trị đang xét. Nếu `N >= N0 + 3`, mở một đợt tăng và **đóng băng N0** cho cả đợt. Không liên tục cập nhật nền trong 60s xác nhận, vì như vậy nền sẽ tự tăng theo đám đông và làm mất điều kiện.
4. Đợt tăng được đóng sau khi `N <= N0 + 1` liên tục 60s; sau đó xây lại nền từ lịch sử mới. Giảm nhiệt chỉ nhả nhu cầu làm mát, không tự thay đổi mốc người của đợt đang diễn ra. Đây là định nghĩa tăng so với nền gần nhất, không phải đo tốc độ tăng người/giây.

**Hai trạng thái nhu cầu, một quyết định tổng hợp:**

- `H` (do nhiệt): đặt ON ngay khi có mẫu nhiệt độ mới hợp lệ > 30°C; nhả khi < 28°C. Trong khoảng 28–30°C, kể cả đúng ngưỡng, giữ giá trị trước đó. Không chờ 60s của camera để xử lý nhiệt độ cao.
- `C` (do đông người): trong một đợt tăng, nếu **N >= N0 + 3 VÀ T > 28°C** cùng đúng liên tục 60s thì đặt ON. Bất kỳ điều kiện nào không còn đúng thì reset thời gian xác nhận, không cộng dồn những đoạn rời rạc. Giữ `N0` của đợt thay vì đổi mốc khi reset timer.
- Khi `C` đang ON, chỉ nhả khi **N <= N0 + 1 liên tục 60s HOẶC T < 27°C liên tục 60s**. Hai timer nhả độc lập; không cộng thời gian từ hai điều kiện thay phiên nhau. Khoảng trung gian giữ `C` để tránh bật/tắt liên tục.
- Nhu cầu tổng `F = H OR C`. Một nhu cầu hết không được gửi OFF nếu nhu cầu kia vẫn ON. Khi `F` chuyển ON thì yêu cầu quạt ON, kể cả lúc Armed. Khi `F` chuyển OFF, chỉ gửi OFF sau thời gian chạy tối thiểu 120s và khi không có khóa bảo vệ ở relay.
- Thời gian chạy tối thiểu tính từ lúc xác nhận yêu cầu ON của chu kỳ tự động đã được áp dụng và đầu ra ON. Nếu quạt đã ON sẵn thì vẫn lấy thời điểm xác nhận này làm mốc bảo thủ; nếu chưa xác định được thời điểm bật sau reconnect thì chờ đủ 120s từ lúc quan sát lại ON. Điều kiện này chỉ hạn chế OFF tự động, không trì hoãn ON hoặc bảo vệ. Lệnh tay vẫn theo chính sách riêng phía trên.

| Tình huống (dữ liệu hợp lệ) | Quyết định Gateway |
|---|---|
| T = 24°C, N tăng từ 1 lên 4 và giữ > 60s | Không bật chỉ vì đông người; điều kiện nhiệt cho C chưa đạt |
| T = 29°C, N0 = 1, N giữ >= 4 trong 60s | C ON → yêu cầu bật sớm nếu chưa có yêu cầu/đầu ra phù hợp |
| T > 30°C dù phòng trống | H ON → yêu cầu bật, không chờ người hoặc 60s |
| T = 27.5°C, C đang ON, N vẫn cao | H có thể OFF nhưng C giữ ON; không tự tắt ở ngưỡng 28°C của luật nhiệt |
| Người giảm về <= N0 + 1 trong 60s, T vẫn > 30°C | C OFF nhưng H ON → vẫn cần quạt |
| C đã nhả, H đã nhả, đủ 120s chạy, relay không khóa | Yêu cầu OFF tự động |

**Dữ liệu lỗi, khôi phục và chuyển lệnh:**

- Tính timer bằng đồng hồ monotonic trên laptop. Nhiệt độ chỉ được dùng nếu mẫu hợp lệ, đúng thứ tự/không trùng và tuổi cuối cùng <= 6s; kiểm tra cả `sensor_ok`, `age_ms` khi nhận và thời gian đã trôi qua tại Gateway. Frame camera phải có nguồn timestamp còn mới, không dùng thời điểm nhận một frame cũ để làm mới dữ liệu.
- Camera quá 3s không cập nhật hoặc báo lỗi: hủy timer kích C, bỏ nền đang khởi tạo; không gán N = 0. Nếu C đã ON thì giữ nhu cầu đó và không tự OFF vì camera biến mất. Khi camera phục hồi, xác nhận lại bằng dữ liệu mới: giữ nền đóng băng của đợt đang ACTIVE để đánh giá nhả; nếu chưa ACTIVE thì xây lại nền 30s. Thời gian mất dữ liệu không được tính vào các timer.
- Nhiệt độ lỗi/quá 6s: hủy các timer xác nhận liên quan, đóng băng nhu cầu H/C đã có và **không phát OFF tự động**. MQTT mất dữ liệu không đồng nghĩa ESP-NOW mất: Node 2 vẫn đánh giá bảo vệ bằng đường riêng. Khi có dữ liệu hợp lệ trở lại, đánh giá trạng thái hiện tại; không phát lại quyết định cũ dựa trên mẫu hết hạn.
- Khi khởi động, chưa biết H cho tới mẫu nhiệt đầu tiên: >30°C thì ON, <28°C thì OFF, còn vùng giữa thì chưa ra quyết định OFF. Nếu camera/nền chưa sẵn sàng, luật H vẫn có thể bật; không suy diễn C từ số 0 mặc định. Gateway chỉ phát OFF khi đủ dữ liệu để loại trừ các nhu cầu đang có hiệu lực.
- Không gửi lặp ON/OFF mỗi telemetry/frame. Gửi khi nhu cầu tổng đổi, timer chạy tối thiểu hết, có hành động tay mới, hoặc cần đồng bộ sau reconnect/phản hồi lỗi. Nếu OFF bị relay chặn, giữ mục tiêu đang chờ và đánh giá lại khi khóa nhả; không bỏ luôn OFF chỉ vì nhu cầu F chưa đổi lần nữa. Mỗi lần thử mới sau thay đổi ngữ cảnh dùng command ID/token mới; không retry vô hạn, có khoảng nghỉ tối thiểu 5s và xác minh trạng thái trước khi thử lại.
- Theo dõi riêng nhu cầu dự kiến, lệnh đang chờ, trạng thái relay xác nhận và can thiệp thủ công. Không dùng `quạt đang ON` để suy ra nhu cầu đã hết hoặc ngược lại. Web local, CoreIOT và web Node 2 phải cùng báo được nguồn/ID lệnh để không nhầm lệnh tay với lệch trạng thái cần tự sửa. Phần metadata này cần bổ sung khi triển khai Gateway; Node 2 hiện mới có command ID trong phản hồi.
- Khi một lệnh tay mới được chấp nhận, hủy mục tiêu/timer OFF tự động đang chờ và đặt cờ giữ lệnh tay. Các thao tác đồng bộ/retry không được âm thầm xóa cờ này. Chỉ lần chuyển F thực sự tiếp theo hoặc một lệnh tay mới mới thay đổi quyền điều khiển; khi F chuyển, xóa cờ và áp dụng chu kỳ tự động mới. Sau restart, không suy đoán nguồn của một trạng thái ON chưa rõ; đọc lại trạng thái, chờ đầu vào hợp lệ và hiển thị việc quyền điều khiển đã khởi tạo lại.
- Ghi sự kiện chuyển H/C, bắt đầu/kết thúc đợt tăng và lý do yêu cầu ON/OFF; kèm T, N, N0 và thời điểm. Bộ đệm người 30s có thể ở RAM, không yêu cầu thêm database lịch sử video. Camera/Armed vẫn xử lý xâm nhập độc lập: sự kiện an ninh không đợi 60s làm mát.

### 4.2. RuleChain cảnh báo (T12, T13)

Gateway gửi kèm trường `armed` trong telemetry môi trường và gửi sự kiện `intrusion` từ `vision_ai`.

```mermaid
flowchart LR
    D["Telemetry từ Gateway"] --> E{"Nhiệt > 32°C<br/>hoặc ẩm > 80%?"}
    E -- Có --> A{"armed?"}
    A -- Không --> W["Alarm WARNING"]
    A -- Có --> C["Alarm CRITICAL"]
    D --> I{"intrusion?"}
    I -- Có --> C
    W --> M["Email khi alarm mới tạo hoặc tăng mức"]
    C --> M
    E -- "Đã hạ dưới ngưỡng nhả" --> X["Xóa alarm"]
```

Alarm môi trường được xóa khi nhiệt < 30°C và ẩm < 75%. Alarm xâm nhập được xóa khi người dùng xác nhận.

### 4.3. Khi mất kết nối

| Sự cố | Vẫn hoạt động | Không hoạt động |
|---|---|---|
| Mất Internet, router vẫn bật | Web local, AI, quạt tự động, MQTT LAN, điều khiển nội bộ, bảo vệ nhiệt/ẩm | Đồng bộ CoreIOT, RuleChain và email |
| Tắt laptop hoặc dừng toàn bộ dịch vụ Gateway | Bảo vệ; web Node 2 nếu router còn chạy và truy cập bằng thiết bị khác | Web laptop, AI và đường nối thiết bị với CoreIOT |
| Tắt router, laptop vẫn chạy | AI, web/log trên chính laptop; bảo vệ qua ESP-NOW nếu radio/kênh được duy trì đúng | MQTT tới board, điều khiển relay từ web laptop, web Node 2 qua LAN, CoreIOT và email |

ESP-NOW không cần router nhưng dùng chung radio với Wi-Fi. Hai board phải giữ cùng kênh; reconnect không được tắt radio hoặc làm dừng lấy mẫu. Cần đo thực tế khi router tắt/bật lại, không suy ra độ tin cậy từ việc gửi đã được xếp hàng. Website vẫn mở trên `localhost` khi router tắt nhưng không có đường điều khiển relay.

Khi khôi phục kết nối, đọc trạng thái thực tế và tiếp tục dữ liệu mới. Không cam kết gửi bù lịch sử cloud trong bản demo; sự kiện local được giữ lại để xem trên website. Không coi bản tin cũ hoặc chỉ số CoreIOT đứng yên là dữ liệu đang cập nhật.

### 4.4. Lưu trữ

- **CoreIOT:** hệ thống lưu trữ có sẵn phía server, lưu telemetry nhiệt/ẩm, số người, trạng thái relay và alarm nhận từ Gateway. Nhóm cấu hình thiết bị/API/dashboard, không tự cài database cloud hoặc viết SQL vào CoreIOT. Cần kiểm tra quyền gửi email và thời hạn lưu dữ liệu của server môn học.
- **Laptop:** SQLite, ban đầu chỉ cần bảng `events` gồm ID, thời gian, loại, trạng thái và đường dẫn ảnh có thể để trống. Ảnh nằm trong thư mục snapshot; không ghi video liên tục. Lưu sự kiện nhiệt/ẩm theo lần chuyển trạng thái, không ghi một sự kiện cho mỗi mẫu 2s.
- Khi camera lỗi, vẫn ghi sự kiện môi trường với lý do không có ảnh. Website hiển thị lỗi/mất dữ liệu camera; không thay bằng số người 0. Cấu hình Armed khởi động mặc định Disarmed và hiển thị rõ để người dùng bật lại.
- Hai nơi lưu không tự đồng bộ toàn bộ. Bản rút gọn không xây database telemetry local, bảng lịch/ROI hoặc cơ chế outbox gửi bù. Live view đọc dữ liệu mới từ Gateway, lịch sử môi trường xem trên CoreIOT; lịch sử sự kiện local vẫn xem được khi mất Internet.

### 4.5. Tổ chức phần mềm

| Thành phần | Cách tổ chức |
|---|---|
| YoloUNO | Firmware module: sensor, indicator, ESP-NOW, networking; tác vụ mạng riêng để lỗi MQTT không chặn đọc cảm biến |
| Node 2 | State machine theo dõi độ mới cảm biến/khóa bảo vệ và module nhận lệnh; chỉ một module được ghi GPIO relay |
| Gateway | Modular monolith theo layered architecture: domain (luật), application (use cases/điều phối), infrastructure (MQTT/YOLO/SQLite), presentation (API/web); ports/adapters và bootstrap riêng, chưa cần microservices |
| CoreIOT | Cấu hình thiết bị, dashboard và RuleChain theo luồng dữ liệu → điều kiện → alarm/email |

Luật vận hành tiện nghi nằm ở Gateway; bảo vệ nhiệt/ẩm độc lập nằm ở Node 2; CoreIOT xử lý alarm/email. Web gọi dịch vụ chung để gửi yêu cầu và lưu sự kiện.

Ranh giới và hướng phụ thuộc Gateway được quy định tại [GATEWAY_ARCHITECTURE.md](GATEWAY_ARCHITECTURE.md). Domain/application không phụ thuộc framework hay implementation MQTT/SQLite; API và adapter gọi use case, không sửa trực tiếp state/cache hoặc truy vấn database của service. Bootstrap chịu trách nhiệm khởi tạo và nối các implementation.

## 5. Tính năng (FR) và mã công nghệ

| FR | Mô tả | Mã |
|---|---|---|
| FR-01 | Node 1 đọc DHT20 mỗi 2 s, kiểm tra hợp lệ, đổi màu LED và gửi mẫu hợp lệ qua MQTT/ESP-NOW với cùng seq; lỗi cảm biến báo MQTT nhưng không phát số đo sai qua ESP-NOW | `T06` |
| FR-02 | Node 2 ép bật quạt/hút ẩm khi vượt ngưỡng hoặc dữ liệu quá hạn, áp dụng hysteresis và ưu tiên bảo vệ; nhận ngưỡng hợp lệ theo phiên bản, lưu NVS và xác nhận trước khi coi là đã áp dụng | `T06` |
| FR-03 | Web nhúng có đăng nhập: xem số đo/độ mới, trạng thái/lý do bảo vệ, điều khiển relay và chỉnh ngưỡng; phân biệt lệnh đang chờ với kết quả thực thi | `T07` |
| FR-04 | Gateway tổng hợp dữ liệu lên CoreIOT; kết hợp nhu cầu nhiệt độ và tăng số người được xác nhận theo mục 4.1.1 để điều khiển quạt; thêm token/command ID, đối chiếu phản hồi/lý do và tôn trọng lệnh tay/bảo vệ | `T08`, `T09` |
| FR-05 | Đồng bộ thiết bị con, telemetry và RPC bằng Gateway MQTT API | `T15` |
| FR-06 | AI đếm người trong vùng camera nhìn thấy; khi Armed và thấy người liên tục > 2 s thì tạo một sự kiện, snapshot, yêu cầu bật CH4 và gửi sự kiện lên server | `T09` |
| FR-07 | Web local: live camera có bounding box, số người, số đo môi trường mới nhất, trạng thái/độ mới, nút relay, bật/tắt Armed (đếm ngược 15 s) và xác nhận báo động | `T10` |
| FR-08 | Dashboard CoreIOT theo template: biểu đồ, chế độ phòng và điều khiển từ xa | `T11` |
| FR-09 | RuleChain xét ngữ cảnh: đặt mức alarm theo chế độ phòng, xử lý xâm nhập, tự xóa alarm khi hết sự cố | `T12` |
| FR-10 | Email khi nhiệt độ/độ ẩm vượt ngưỡng hoặc xâm nhập đã xác nhận; gửi theo lần phát sinh alarm, không gửi lặp theo mỗi telemetry/frame | `T13` |
| FR-11 | Trang sự kiện do nhóm thiết kế: tự ghi nhận xâm nhập, quá nhiệt/ẩm; xem loại, thời điểm, trạng thái và ảnh nếu camera sẵn sàng; lọc theo loại/ngày | `N06` |

## 6. Điểm dự kiến

| Mã | Thành phần | Điểm |
|---|---|---:|
| `T06` | ESP-NOW | 1.5 |
| `T07` | Web server trên thiết bị | 1.0 |
| `T08` | Local IoT Gateway | 1.0 |
| `T09` | AI trên Gateway | 1.0 |
| `T10` | Giao diện trên Gateway | 1.0 |
| `T11` | CoreIOT template, dashboard | 1.0 |
| `T12` | RuleChain | 1.0 |
| `T13` | Cảnh báo email | 0.5 |
| `T15` | IoT Gateway trên CoreIOT *(GV đã duyệt)* | 2.0 |
| **Công nghệ** | Tổng 10.0, tính tối đa | **8.0** |
| `N06` | Dashboard tự thiết kế phát hiện và ghi sự kiện *(GV đã duyệt)* | **1.0** |
| **Báo cáo** | Theo mẫu | **2.0** |

Điểm tối đa là 10.0. Đây là mục tiêu; mỗi mã chỉ được tính khi có minh chứng.

$$\text{Điểm} = \min\left(10,\ \min(8,\Sigma T) + \text{Báo cáo}\ (\leq 2) + \min(1,\Sigma N)\right)$$

## 7. Đo đạc và kiểm thử

| STT | Chỉ tiêu | Cách đo | Mục tiêu |
|---:|---|---|---|
| 1 | Độ trễ Node 1 → CoreIOT | 20 lần, đối chiếu cùng mẫu từ lúc có số đo tới lúc server nhận; phải đồng bộ/hiệu chỉnh đồng hồ hoặc dùng phép đo tham chiếu, không chỉ lấy timestamp server và không trừ uptime với Unix time | < 2 s, không gồm thời gian chờ chu kỳ lấy mẫu |
| 2 | Độ trễ điều khiển tới Node 2 | 20 lần, tới khi có phản hồi | < 1.5 s |
| 3 | Mất gói ESP-NOW | 100 mẫu hợp lệ thực sự được phát ở 2 m, 5 m, 10 m; đo tại receiver theo seq, tách lỗi cảm biến khỏi mất gói; thử thêm router tắt và reconnect | < 2% ở điều kiện đo đã nêu; báo riêng gián đoạn reconnect |
| 4 | Phản hồi bảo vệ | Từ lúc nhận gói vượt ngưỡng tới lúc đóng relay | < 500 ms |
| 5 | AI phát hiện người/xâm nhập | Video/camera có 20–30 lượt có người và đoạn không có người được gán nhãn; confusion matrix theo tình huống có/không xâm nhập, đo FPS trên laptop | Accuracy sự kiện > 90%, ≥ 10 FPS; đánh giá số đếm người riêng |
| 6 | Độ trễ email | Từ lúc sự kiện được xác nhận tới hộp thư khi Internet/mail hoạt động; báo riêng 2s xác nhận AI | Ghi số đo thực tế, không cam kết thời gian dịch vụ email |
| 7 | Ưu tiên và lỗi cảm biến | Gửi OFF khi đang khóa từ cả ba giao diện; rút DHT20 quá 10s; đưa nhiệt/ẩm qua ngưỡng nhả và kiểm tra lại | Khóa không bị vượt, trạng thái/lý do đúng, không coi mẫu lỗi là an toàn |
| 8 | Armed và lỗi camera | Thử Bình thường/Armed, đếm ngược, người đứng liên tục, rời rồi vào lại; rút camera | Không báo xâm nhập khi Bình thường, không gửi lặp mỗi frame, lỗi camera hiển thị không xác định |
| 9 | Cảnh báo theo chế độ | Tạo cùng một mức nhiệt ở Bình thường và Armed | Đúng mức WARNING/CRITICAL, không gửi email lặp |
| 10 | Cấu hình và lệnh cũ | Đổi ngưỡng/restart, gửi cấu hình sai/sai revision; phát lại command ID và token hết hạn/thuộc boot trước | Không áp dụng cấu hình một phần; lưu được cấu hình; chặn lệnh cũ theo cửa sổ đã định nghĩa, nêu rõ giới hạn cache và radio v1 |
| 11 | Nhiệt độ kết hợp tăng người | T = 24/29/31°C, N tăng +3; thử 59s/60s, đứt điều kiện giữa chừng, C đang ON khi T xuống 27.5°C | Không bật ở 24°C do người; bật sớm ở 29°C sau đủ 60s; nhiệt >30°C không chờ camera; nền không trôi trong xác nhận |
| 12 | Nhả quạt, lỗi và lệnh tay | Giảm người nhưng còn nóng; giảm nhiệt nhưng C còn ON; camera/sensor stale; OFF bị bảo vệ chặn rồi nhả; reconnect và thao tác tay | Chỉ tự OFF khi hết cả hai nhu cầu/đủ thời gian; không coi lỗi là trống; timer không cộng dồn sai; có đối chiếu lại lệnh bị chặn, không spam lệnh |

## 8. Kế hoạch triển khai

Node 2 dùng mạch **YD-ESP32-C3-4IN4OUT** (relay CH1–CH4 = GPIO 4, 5, 6, 7, mức kích HIGH, cấp nguồn relay 9–24 V DC). Firmware bảo vệ/MQTT/web/config NVS đã có host tests; ngày 10/12/2026 đã thử trên mạch: nhận ESP-NOW, MQTT, điều khiển relay, bảo vệ nhiệt và ép CH1/CH3 khi rút DHT20. Chưa thử web nhúng, lưu ngưỡng NVS, độ trễ và mất gói. Bản compile-check không ghi GPIO. Gateway đã bổ sung handshake lệnh và phản hồi, mock chỉ tương thích giao tiếp chứ không mô phỏng bảo vệ thật. Chưa kiểm chứng tải, ESP-NOW, NVS khi mất điện hoặc thời gian phản hồi trên mạch. Xem [hướng dẫn Node 2](../firmware/node2_relay_bridge/README.md).

### 8.1. Thứ tự công việc

1. Node 1 và Node 2 trên mạch thật: ESP-NOW, bảo vệ, web (`T06`, `T07`).
2. Ghép Node 2 với Gateway và CoreIOT; chạy lại các phần đã thử bằng mock.
3. AI camera, web local và trang sự kiện (`T09`, `T10`, `N06`).
4. Chuyển luật quạt sang Gateway, triển khai bộ đệm người/timer/H–C theo mục 4.1.1 và metadata nguồn lệnh; thêm chế độ Armed và RuleChain cảnh báo mới. Luật kết hợp mới chỉ được thiết kế, chưa có trong code hiện tại.
5. Đo đạc, quay video 5–10 phút, viết báo cáo, nộp tuần 16.

### 8.2. Kịch bản demo

1. **Bình thường:** xem nhiệt/ẩm trên CoreIOT, bật/tắt tải, chứng minh quạt tự chạy theo ngưỡng và email cảnh báo mức WARNING.
2. **Canh gác:** bật Armed, chờ đếm ngược; tạo lại mức nhiệt cao để thấy email CRITICAL; người vào vùng nhìn thấy quá 2 s thì bật đèn báo động, xem snapshot/lịch sử và email; xác nhận để tắt báo động.
3. **Mất Internet:** ngắt WAN nhưng giữ router bật; web trên laptop vẫn điều khiển relay, AI và ghi sự kiện local tiếp tục; cloud/email gián đoạn.
4. **Gateway dừng:** dừng toàn bộ dịch vụ hoặc tắt laptop, giữ router; bảo vệ vẫn chạy và có thể mở web Node 2 từ thiết bị khác trong LAN.
5. **Router tắt:** giữ nguồn hai board, xác nhận ESP-NOW vẫn kích bảo vệ bằng số đo thực, ghi khoảng gián đoạn nếu có; web laptop không điều khiển relay được.
6. **Khôi phục:** bật lại router/Gateway, kiểm tra dữ liệu mới và trạng thái đầu ra; không tuyên bố gửi bù toàn bộ lịch sử. Nếu hạ ngưỡng để demo phải ghi rõ và khôi phục cấu hình sau thử.

## 9. Phân công

| Thành viên | Nhiệm vụ | Mã |
|---|---|---|
| 1 | Firmware Node 1, Node 2, đo ESP-NOW | `T06`, `T07` |
| 2 | Gateway, AI | `T08`, `T09`, `T15` |
| 3 | Web local, sự kiện, CoreIOT | `T10`–`T13`, `N06` |

## 10. Hướng phát triển (ngoài phạm vi)

Lịch hoạt động và tự tắt thiết bị; tự bật Armed theo giờ; vùng cấm vẽ trên web theo lịch; tự điều khiển đèn theo số người; xuất CSV; gửi bù dữ liệu khi mất Internet lâu; chế độ Auto/Manual riêng; OTA (`T14`). Luật quạt kết hợp nhiệt độ và mức tăng người ở mục 4.1.1 đã chuyển vào phạm vi chính.

## 11. Checklist trước khi nộp

- [ ] Repo GitHub công khai hoặc cấp quyền cho GV, không lộ mật khẩu/token, commit thể hiện đóng góp của cả 3 người.
- [ ] Video 5–10 phút thể hiện từng mã được tính điểm trên phần cứng thật.
- [ ] Báo cáo `[ClassCode]_[GroupCode]_IoTReport.pdf` theo mẫu, có bảng tự đánh giá, bảng phân công, ít nhất 5 tài liệu tham khảo.
- [ ] Ghi rõ phần dùng lại, phần tự làm và mức độ sử dụng công cụ AI.
