# ĐỀ XUẤT ĐỀ TÀI ĐỒ ÁN MÔN HỌC — INTERNET OF THINGS (IoT)

> **Học kỳ 261 (2026–2027)** · Trường ĐH Bách Khoa TP.HCM (HCMUT) · GV hướng dẫn: **TS. Nguyễn Hòa Hưng**

---

## 1. Thông tin chung & Mục tiêu

- **Tên đề tài (Tiếng Việt):** Hệ thống Giám sát Môi trường, An ninh và Điều khiển Tự động cho Phòng Lab / Phòng Thông Minh tích hợp IoT Gateway và Edge Vision AI
- **Tên đề tài (Tiếng Anh):** *Smart Lab & Server Room Environmental, Security Monitoring and Automated Control System with Local IoT Gateway and Edge Vision AI*
- **Mô hình kiến trúc:** **Hai luồng cảm biến:** YoloUNO gửi telemetry trực tiếp lên **Local IoT Gateway qua Wi-Fi/MQTT**, đồng thời gửi số đo trực tiếp sang board relay bằng **ESP-NOW** (`T06`) để bảo vệ tại chỗ. Gateway đồng bộ hai chiều với **CoreIOT** (`T08`, `T15`); board relay có **On-device Web Server** (`T07`).
- **Chi phí mua thêm phần cứng mục tiêu:** **0 VNĐ** nếu mượn được 2 mạch tại lab 301B9 / 812H6 cùng nguồn, tải demo và dùng laptop/router sẵn có; xác nhận thiết bị thực tế trước khi chốt chi phí.
- **Mục tiêu điểm số:** **10.0 / 10.0** (Công nghệ: `10.0đ` → khóa trần `8.0/8.0`; Nâng cao: `1.0/1.0`; Báo cáo: `2.0/2.0`).

---

## 2. Bài toán thực tế & Lý do chọn mô hình

### 2.1. Bài toán
Các phòng lab thiết bị hoặc phòng server vừa và nhỏ thường gặp 3 vấn đề:
1. **Giám sát môi trường & tự động bảo vệ thiết bị:** Nhiệt độ tăng cao hoặc độ ẩm vượt ngưỡng có thể gây hư hỏng phần cứng, nhưng hệ thống chỉ dựa vào Cloud sẽ mất tác dụng nếu mạng Internet/Wi-Fi bị gián đoạn.
2. **An ninh & kiểm soát ra vào:** Cần đếm số người trong phòng theo thời gian thực, phát hiện quá tải, cảnh báo xâm nhập ngoài giờ (*Armed Mode*) hoặc xâm nhập vùng cấm (*Restricted Zone*) mà không đẩy luồng video thô lên Cloud (tránh tốn băng thông và lộ dữ liệu riêng tư).
3. **Lãng phí điện năng:** Quên tắt đèn/quạt khi phòng trống hoặc sau giờ đóng cửa phòng lab; chưa có thống kê khung giờ cao điểm để điều chỉnh chế độ làm mát hợp lý.

### 2.2. Lý do chọn mô hình IoT Gateway + Local Fail-Safe
- **Tích hợp nhiều thiết bị phối hợp:** Nút cảm biến biên (`YoloUNO + DHT20`) phối hợp trực tiếp với nút chấp hành (`ESP32-S3 4-Relay`) và tổng hợp về `Local IoT Gateway (Laptop)` trước khi đồng bộ lên `CoreIOT`.
- **Xử lý AI tại chỗ (Edge Gateway):** Mô hình Vision AI (YOLO OpenVINO) chạy cục bộ trên Laptop Gateway, chỉ gửi kết quả nhẹ (số người, cờ đột nhập) lên CoreIOT.
- **Chịu lỗi 3 tầng:**
  - *Mất Internet / sập CoreIOT nhưng mạng nội bộ còn hoạt động:* Gateway, Web App (`T10`), AI (`T09`) và điều khiển MQTT nội bộ tiếp tục hoạt động; đồng bộ cloud và email bị gián đoạn.
  - *Tắt Gateway / mất kết nối Wi-Fi nội bộ:* Hai board vẫn có thể trao đổi qua **ESP-NOW (`T06`)** để relay tự bảo vệ nhiệt/ẩm, với điều kiện duy trì radio và cùng kênh. Không còn điều khiển từ website laptop khi mất đường mạng tới relay.
  - *Gateway hỏng nhưng router còn hoạt động:* Có thể điều khiển qua **On-device Web Server (`T07`)** bằng một thiết bị khác trong cùng mạng. Không mặc định có truy cập web khi router tắt; SoftAP dự phòng chưa thuộc phạm vi lõi.

---

## 3. Danh sách phần cứng (Khớp Mục 2.6 Template Báo cáo)

| STT | Thiết bị / Linh kiện | Giao tiếp | SL | Vai trò trong hệ thống |
|---:|---|---|---:|---|
| 1 | **YoloUNO (ESP32-S3) + Cảm biến DHT20** *(mượn lab)* | I2C, Wi-Fi/MQTT, ESP-NOW | 1 | **Node 1 (Sensor Node):** Đọc nhiệt/ẩm mỗi 2s; đổi màu LED RGB; gửi cùng mẫu đo trực tiếp lên Gateway qua MQTT và sang Node 2 qua ESP-NOW |
| 2 | **Mạch ESP32-S3 4 kênh Relay** (`QSZNTEC` hoặc hộp đen, *mượn lab*) | ESP-NOW, Wi-Fi, HTTP, MQTT | 1 | **Node 2 (Actuator & Safety Node):** `CH1: Quạt`, `CH2: Đèn phòng`, `CH3: Thiết bị hút ẩm`, `CH4: Đèn báo động`; nhận lệnh từ Gateway, áp dụng bảo vệ nhiệt/ẩm tại chỗ, gửi trạng thái thực tế/lý do về Gateway; chạy web nhúng. Không chuyển tiếp lại telemetry cảm biến lên Gateway |
| 3 | **Laptop của nhóm** *(32GB RAM, Intel CPU/iGPU/NPU + 1 Camera duy nhất)* | Wi-Fi, MQTT, HTTP/WS | 1 | **Local Edge IoT Gateway:** Chạy Mosquitto MQTT Broker, Python Gateway đồng bộ CoreIOT, Vision AI (YOLO OpenVINO), SQLite Event Store và Web App giám sát/điều khiển |
| 4 | **Router Wi-Fi 2.4 GHz** *(sẵn có hoặc mượn)* | Wi-Fi, WAN/Internet | 1 | Tạo mạng nội bộ cho hai board và laptop; cấu hình kênh cố định để thử Wi-Fi cùng ESP-NOW; có thể ngắt WAN riêng để demo mất Internet |
| 5 | **Nguồn, cáp và tải demo điện áp thấp** *(xác nhận khả năng mượn)* | USB, đầu nối relay | 1 bộ | Hai cáp USB dữ liệu + cáp dự phòng, nguồn đúng thông số board/tải, quạt DC, đèn phòng, đèn mô phỏng máy hút ẩm và đèn báo động; xác nhận với GV việc dùng tải mô phỏng |

> [!NOTE]
> **Lưu ý kỹ thuật khi mượn thiết bị tại lab (301B9 / 812H6):**
> - Dùng **2 thẻ sinh viên** trong nhóm để mượn **1 bộ YoloUNO (kèm DHT20 + dây Grove)** và **1 mạch ESP32-S3 4 kênh Relay** (mang theo 2–3 cáp USB-C truyền dữ liệu).
> - Ghi lại model, ảnh hai mặt, GPIO relay, mức kích active-high/low, sơ đồ chân và điện áp nguồn. Không giả định USB cấp đủ nguồn cuộn hút hoặc mọi board đều dùng 12V; kiểm tra tài liệu đúng model trước khi đấu nối.
> - Router 2.4 GHz và hai board dùng **cùng một kênh cố định**. Khi router mất nguồn, firmware giữ radio/kênh ESP-NOW và quản lý reconnect để hạn chế gián đoạn; phải đo mất gói khi hoạt động đồng thời, không mặc định không mất gói.
> - Nguồn camera cho AI chỉ dùng **1 camera duy nhất** (Webcam laptop hoặc 1 điện thoại cài IP Webcam đặt cố định).
> - Relay chỉ **ON/OFF**, không điều chỉnh tốc độ quạt hay độ sáng đèn. Relay đóng/ngắt nguồn riêng phù hợp cho tải. Demo dùng tải điện áp thấp; điều khiển AC và tải điện lưới không thuộc phạm vi lõi.

---

## 4. Sơ đồ Kiến trúc hệ thống & Luồng dữ liệu 2 chiều

```mermaid
flowchart LR
    subgraph Edge["Tầng Thiết bị Biên (2 mạch mượn lab)"]
        N1["Node 1: YoloUNO + DHT20\nĐọc nhiệt-ẩm mỗi 2s\nMQTT lên Gateway + ESP-NOW sang relay"]
        N2["Node 2: ESP32-S3 4-ch Relay\nCH1 Quạt, CH2 Đèn phòng\nCH3 Hút ẩm, CH4 Đèn báo động\nBảo vệ nhiệt-ẩm luôn hiệu lực\nOn-device Web Server (T07)"]
    end

    subgraph GW["Tầng Local Edge IoT Gateway (Laptop)"]
        BR["Local MQTT Broker\n(Mosquitto)"]
        GWC["Gateway Core (T08 + T15)\nThingsBoard Gateway MQTT API"]
        AI["Edge Vision AI (T09)\nYOLO OpenVINO (1 Camera)\n• Đếm người (people_count)\n• Armed Mode & Vùng cấm ROI"]
        WEB["Local Web App (T10 + N06)\nCamera, biểu đồ, điều khiển\nLịch hoạt động, ROI theo lịch\nLịch sử sự kiện + snapshot"]
        DB[("SQLite + Thư mục Ảnh\n(Event & Telemetry Store)")]
    end

    subgraph Cloud["Tầng Cloud (CoreIOT Platform)"]
        CI["CoreIOT Server\nGateway Sync (T15)\nLưu telemetry + Dashboard (T11)\nRuleChain sự kiện (T12)\nCảnh báo Email (T13)"]
    end

    N1 -- "ESP-NOW (T06)\nNhiệt-ẩm + Cờ cảnh báo" --> N2
    N1 -- "Wi-Fi / MQTT\nTelemetry cảm biến trực tiếp" --> BR
    N2 <--> |Wi-Fi / MQTT: trạng thái và lệnh| BR
    BR <--> GWC
    AI -- "Số người + Sự kiện AI" --> GWC
    AI --> DB
    WEB <--> GWC
    WEB <--> DB
    GWC <--> |Internet / Gateway MQTT API: Connect, Telemetry, RPC| CI
```

### 4.1. Vai trò Gateway, Mosquitto và CoreIOT

- **Gateway là laptop tại phòng**, chạy Python, AI, SQLite và web app. Không cần thuê VPS, tên miền hay tự triển khai cloud server. Khi vận hành thực tế có thể thay laptop bằng Mini PC/Raspberry Pi phù hợp.
- **Mosquitto chạy trên laptop**, làm MQTT broker cho YoloUNO, relay và Python Gateway. Broker chuyển tin theo topic, không quyết định khi nào bật quạt. Python Gateway là cầu nối ứng dụng lên CoreIOT; không mặc định broker tự đồng bộ cloud.
- **CoreIOT chỉ giao tiếp với Gateway** trong kiến trúc này. Các thiết bị con `env_sensor`, `relay_controller`, `vision_ai` được biểu diễn riêng trên cloud nhưng không kết nối trực tiếp từ board lên CoreIOT.
- **Camera nối vào laptop**. AI tạo `people_count` và sự kiện; video trực tiếp/snapshot phục vụ website local, không gửi video thô lên CoreIOT.
- **Wi-Fi nội bộ khác Internet:** laptop và board giao tiếp qua router dù WAN mất; router tắt thì mất đường MQTT nội bộ. ESP-NOW là đường trực tiếp giữa hai board, không qua router/Mosquitto nhưng vẫn cần radio Wi-Fi bật và cùng kênh.
- MQTT cung cấp topic, QoS, retained state và Last Will. Lệnh dùng thao tác đặt trạng thái (`set ON/OFF`) cùng `command_id`, thời hạn; không retained lệnh tức thời. QoS không thay thế phản hồi thực thi của relay; trạng thái có timestamp/online để tránh hiểu bản tin retained cũ là dữ liệu hiện tại.

### 4.2. Topic và hợp đồng dữ liệu dự kiến

| Topic | Bên gửi → bên nhận | Nội dung |
|---|---|---|
| `lab/env_sensor/telemetry` | YoloUNO → Python Gateway | `sample_id`, `seq`, nhiệt độ, độ ẩm, tình trạng cảm biến; Gateway ghi thời điểm nhận; topic giữ tương thích gateway hiện có |
| `lab/relay/command` | Gateway → Node 2 | `command_id`, kênh, trạng thái ON/OFF, nguồn yêu cầu, thời hạn |
| `lab/relay/state` | Node 2 → Gateway | Trạng thái đầu ra đã áp dụng, `command_id` nếu có, lý do/khóa bảo vệ, độ mới dữ liệu cảm biến |
| `lab/relay/status` | Node 2 / Last Will → Gateway | Online/offline; mất kết nối được phát hiện sau timeout, không tức thời |

Mẫu ESP-NOW v1 mang cùng `seq` và số đo hợp lệ với bản MQTT; MQTT có thêm `sample_id` theo boot để phân biệt sau khởi động lại. Node 2 không publish lại mẫu đó như telemetry cảm biến. Tên topic/schema triển khai hiện tại được chốt tại `docs/INTERFACE.md`; các topic relay ngắn trong bảng trên là dự kiến, chưa phải migration code. Mock cần cập nhật theo cùng schema khi tích hợp. Trạng thái ON của đầu ra relay không chứng minh quạt đang quay hoặc máy hút ẩm đang hoạt động nếu chưa có cảm biến phản hồi tải.

### 4.3. Architecture style và ranh giới module

Hệ thống dùng kiến trúc **Edge–Gateway–Cloud**, giao tiếp theo sự kiện qua MQTT và đường bảo vệ trực tiếp ESP-NOW. Không ép mọi thành phần dùng cùng một kiểu kiến trúc; không cần chia microservices cho phạm vi đồ án.

| Thành phần | Kiểu tổ chức | Ranh giới trách nhiệm |
|---|---|---|
| Gateway Python | **Modular monolith, phân tầng** | Một ứng dụng chia module giao tiếp, AI, nghiệp vụ, lưu trữ và API/web |
| YoloUNO | **Firmware chia module, tác vụ định kỳ và sự kiện kết nối** | Đo/kiểm tra cảm biến, tạo mẫu, cập nhật LED, truyền MQTT và ESP-NOW độc lập |
| ESP32-S3 relay | **Firmware chia module, state machine và phân xử đầu ra** | Thu nhận yêu cầu/số đo, đánh giá bảo vệ, áp dụng đầu ra tại một nơi, phản hồi trạng thái |
| CoreIOT | **Cấu hình nền tảng, luồng sự kiện bằng RuleChain** | Device/gateway, dashboard, lưu telemetry, quản lý alarm và email; không xây lại server của nền tảng |

**Các lớp/module Gateway:**

| Module | Công việc | Nguyên tắc phụ thuộc |
|---|---|---|
| `transport/` | Local MQTT, CoreIOT Gateway API, reconnect, chuyển đổi bản tin | Đưa dữ liệu/yêu cầu vào services; không tự chứa luật bật/tắt |
| `vision/` | Đọc camera, YOLO OpenVINO, kết quả nhận diện và tình trạng camera | Phát kết quả cho services; không trực tiếp điều khiển relay |
| `services/` | Automation, lịch, ROI, Auto/Manual, lệnh, sự kiện, đồng bộ cloud | Là nơi dùng chung logic cho yêu cầu web và CoreIOT |
| `storage/` | SQLite, schema/migration, repositories, truy vấn và ghi dữ liệu | Cung cấp thao tác lưu trữ; không quyết định vận hành thiết bị |
| `web/` | FastAPI, live view, API cấu hình/điều khiển, giao diện | Gọi services; không ghi GPIO, gửi MQTT tùy ý hoặc tự có bộ luật riêng |

Luồng điển hình: MQTT/AI → services → yêu cầu đặt đầu ra → transport MQTT → Node 2 → phản hồi trạng thái → services → lưu trữ/UI/cloud. API/web không truy cập database trực tiếp; nghiệp vụ gọi repositories. Services có thể gọi adapter giao tiếp/lưu trữ qua giao diện rõ ràng, tránh import vòng. Mosquitto là tiến trình broker riêng; modular monolith mô tả cách tổ chức ứng dụng Python, không phải gộp broker vào Python. Xử lý camera và reconnect không được chặn vòng điều khiển/API; chọn worker/task phù hợp khi triển khai, không cần tách thành dịch vụ mạng độc lập.

**Module YoloUNO:** `sensor`, `telemetry`, `espnow`, `indicator`, `connectivity`. Mỗi chu kỳ tạo một mẫu đã kiểm tra rồi phân phối cho hai đường truyền; lỗi/retry MQTT không chặn đọc DHT20 hoặc gửi ESP-NOW. Quản lý reconnect theo kênh và kiểm thử với router tắt/bật lại.

**Module relay:** `mqtt_commands`, `espnow_receiver`, `local_web`, `safety`, `output_controller`, `state_reporter`, `connectivity`. Callback chỉ kiểm tra/đưa dữ liệu vào hàng đợi; xử lý chính nằm ngoài callback. **Chỉ `output_controller` được ghi GPIO relay**; MQTT/web/safety cung cấp yêu cầu và khóa bảo vệ cho bộ phân xử này. Mọi đường điều khiển đều phải tuân thủ cùng chính sách ưu tiên ở mục 5.1.

State machine relay theo dõi các trạng thái độc lập: kết nối Gateway (online/offline), dữ liệu cảm biến (fresh/stale), khóa nhiệt/ẩm (active/inactive) và yêu cầu đầu ra. Không gộp chúng thành một chế độ loại trừ nhau: relay có thể online và đang bảo vệ cùng lúc. Quy tắc bảo vệ luôn có hiệu lực, trạng thái cuối cùng và lý do được báo về Gateway.

**Cấu hình CoreIOT:** đăng ký gateway và ba thiết bị con → nhận/lưu telemetry → RuleChain kiểm tra ngưỡng/sự kiện → tạo/xóa alarm và gửi email có chống lặp. Dashboard đọc dữ liệu nền tảng và gửi RPC qua Gateway. Không triển khai lại luật tiện nghi theo người/lịch trên cloud khi Gateway đã phụ trách; cấu hình/export nằm trong `coreiot/`.

### 4.4. Database và lưu trữ local/cloud

**CoreIOT có hệ thống lưu trữ phía server do nền tảng quản lý.** Nhóm không cài database riêng cho CoreIOT, không truy cập SQL trực tiếp; cấu hình thiết bị/gateway và gửi telemetry qua API. Khả năng truy vấn, thời gian giữ dữ liệu và gửi email phụ thuộc quyền/cấu hình của server môn học, cần kiểm tra khi tích hợp.

**Gateway dùng SQLite trên laptop**, không cần cài thêm database server. Database local phục vụ website, cấu hình vận hành, sự kiện camera và hoạt động khi mất Internet. CoreIOT không thay thế database local, và hai nơi không tự đồng bộ toàn bộ: Gateway chọn dữ liệu gửi lên, theo dõi mục chờ và chống trùng khi gửi lại.

| Nơi lưu | Dữ liệu | Bên chịu trách nhiệm |
|---|---|---|
| CoreIOT | Telemetry nhiệt/ẩm, số người, trạng thái relay, trạng thái thiết bị và alarm gửi lên cloud | Nền tảng lưu trữ; nhóm cấu hình và gửi dữ liệu |
| SQLite local | Telemetry, lịch sử số người, sự kiện, lệnh/kết quả, lịch, vùng cấm, cấu hình và mục chờ đồng bộ | Module `storage/` của Gateway |
| Thư mục snapshot local | Ảnh theo sự kiện; database lưu đường dẫn và metadata | Gateway; không lưu video liên tục trong phạm vi lõi |
| Bộ nhớ bền vững Node 2 | Ngưỡng/hysteresis và cấu hình bảo vệ cần để chạy độc lập | Firmware relay; không cần database server trên board |

Các bảng SQLite dự kiến:

| Bảng | Trường/nội dung chính |
|---|---|
| `telemetry` | Mẫu đo và nguồn, sample_id, thời gian nhận, nhiệt độ, độ ẩm, độ hợp lệ |
| `occupancy` | Thời gian, số người, tình trạng/độ mới camera; không coi lỗi là số người 0 |
| `events` | event_id, loại, thời gian gốc, trạng thái, đường dẫn snapshot, tình trạng gửi cloud |
| `commands` | command_id, nguồn, thời điểm, kênh, yêu cầu ON/OFF, kết quả, lý do |
| `relay_states` | Thời gian, trạng thái đầu ra, khóa bảo vệ, lý do và command_id liên quan |
| `schedules` | Lịch hoạt động và thời gian chờ phòng trống |
| `restricted_zones` | Polygon ROI, trạng thái bật/tắt và lịch có hiệu lực |
| `settings` | Auto/Manual, Armed/Disarmed, sức chứa, ngưỡng vận hành và cấu hình ứng dụng |
| `sync_outbox` | Dữ liệu/sự kiện chờ gửi, ID chống trùng, số lần thử và trạng thái xử lý |

Schema là thiết kế dự kiến, được tinh chỉnh khi chốt hợp đồng dữ liệu. Dùng migration và transaction cho các cập nhật liên quan; thêm chỉ mục thời gian/loại sự kiện cho truy vấn lịch sử. Tần suất ghi telemetry, thời gian giữ dữ liệu và dọn snapshot phải cấu hình để tránh đầy ổ đĩa; bản tin mới nhất trong RAM/MQTT không thay thế lịch sử database. Đồng bộ cấu hình bảo vệ với Node 2 cần phản hồi xác nhận trước khi UI coi là đã áp dụng; firmware không phụ thuộc truy cập SQLite để bảo vệ tại chỗ.

---

## 5. Bảng Đặc tả Tính năng (FR) & Ánh xạ Mã Công nghệ

*(Khớp Mục 1.4 và Mục 2.4 trong [IoTReport_Template.docx](file:///c:/Vy_bk/IOT/IoTReport_Template.docx))*

| Mã FR | Mô tả Functional Requirement (cụ thể, đo kiểm được) | Thiết bị / Thành phần | Mã CN | Điểm |
|---|---|---|---:|---:|
| **FR-01** | Đọc DHT20 mỗi 2s; đổi màu LED theo mức môi trường; gửi cùng mẫu trực tiếp lên Gateway qua Wi-Fi/MQTT và sang Node 2 qua ESP-NOW. Hiển thị độ mới và tình trạng dữ liệu | Node 1 (`YoloUNO`) | `T06` | 1.5 |
| **FR-02** | **Bảo vệ tại chỗ luôn có hiệu lực:** Node 2 nhận số đo ESP-NOW, ép bật CH1 khi nhiệt độ > 32°C hoặc CH3 khi độ ẩm > 80%, kể cả khi Gateway/router ngừng hoạt động. Mục tiêu < 500 ms từ lúc nhận gói hợp lệ vượt ngưỡng đến kích đầu ra; có hysteresis và trạng thái dữ liệu hết hạn | Node 2 (`ESP32 4-Relay`) | `T06` | *(gộp)* |
| **FR-03** | **On-device Web Server:** Hiển thị số đo ESP-NOW gần nhất, độ mới, trạng thái/lý do bảo vệ; điều khiển relay trực tiếp qua IP local khi Gateway tắt nhưng mạng nội bộ còn hoạt động. Mọi lệnh tuân thủ bảo vệ tại Node 2 | Node 2 (`ESP32 4-Relay`) | **`T07`** | 1.0 |
| **FR-04** | **Local IoT Gateway:** Tổng hợp telemetry trực tiếp từ Node 1, trạng thái từ Node 2 và kết quả AI; gửi lên CoreIOT. Tiếp nhận yêu cầu từ web/CoreIOT, quyết định vận hành và chuyển lệnh xuống relay; nhận phản hồi trước khi xác nhận kết quả | Laptop Gateway | **`T08`** | 1.0 |
| **FR-05** | **Đồng bộ Gateway CoreIOT:** Sử dụng **ThingsBoard Gateway MQTT API** để tự động khai báo, quản lý kết nối và đồng bộ dữ liệu/RPC cho các thiết bị con (`env_sensor`, `relay_controller`, `vision_ai`) trên CoreIOT | Laptop ↔ CoreIOT | **`T15`** | 2.0 |
| **FR-06** | **Edge Vision AI:** Xử lý webcam laptop hoặc video test; đếm người trong vùng nhìn thấy, phát hiện người khi Armed và người trong ROI đang có hiệu lực (dùng điểm chân bounding box với `cv2.pointPolygonTest`), xác nhận liên tục quá 2s rồi tạo sự kiện. Hiển thị lỗi/mất camera thay vì gán số người bằng 0 | Laptop AI Engine | **`T09`** | 1.0 |
| **FR-07** | **Local Web App:** Live camera có bounding box/ROI; số người, biểu đồ/log cảm biến và trạng thái relay. Điều khiển thủ công CH1/CH2/CH3, xem/xác nhận báo động CH4; tách Auto/Manual khỏi Armed/Disarmed. Điều khiển local khi mất Internet chỉ khi LAN còn hoạt động | Laptop Web App | **`T10`** | 1.0 |
| **FR-08** | **Thống kê & vận hành theo người:** Lưu số người/nhiệt/ẩm vào SQLite, biểu đồ theo giờ và quá tải sức chứa; trong Auto, bật quạt sớm hơn theo ngưỡng nhiệt thấp hơn khi đông người. Bật đèn khi có người trong giờ hoạt động; tắt khi phòng trống liên tục quá T. Phân tích quyết định thời điểm ON/OFF, không thay đổi tốc độ quạt | Laptop Gateway + Web App | `T09`, `T10` | *(gộp)* |
| **FR-09** | **Lịch hoạt động:** Người dùng cấu hình giờ mở/đóng theo ngày và T trên website. Khi Auto và đến giờ đóng cửa: nếu xác nhận phòng trống thì yêu cầu tắt CH1–CH3 và chuyển Armed, nhưng không vượt khóa bảo vệ nhiệt/ẩm; nếu còn người thì ghi sự kiện/cảnh báo và chờ trống. Trong Manual, chỉ cảnh báo/đề nghị thay vì tự đổi đầu ra | Laptop Gateway + Web App | `T10`, `T13` | *(gộp)* |
| **FR-10** | **CoreIOT:** Lưu telemetry nhiệt/ẩm và trạng thái relay, xem lịch sử/biểu đồ, số người/sự kiện tổng hợp; điều khiển CH1/CH2/CH3 từ xa qua Gateway. RuleChain đánh giá ngưỡng/sự kiện đã xác nhận, tạo/quản lý alarm và gửi email theo loại sự kiện, có chống gửi lặp; không chạy bản sao các luật vận hành quạt/đèn của Gateway | CoreIOT Platform | **`T11`**, **`T12`**, **`T13`** | 2.5 |
| **FR-11** | **Lịch sử sự kiện:** Tự phát hiện và lưu sự kiện an ninh, quá tải, quá nhiệt/ẩm, quá giờ còn người; gồm loại, thời điểm, trạng thái, ảnh snapshot có bounding box khi camera sẵn sàng. Lọc theo ngày/loại, xem ảnh và xuất CSV. Khi xâm nhập đã xác nhận, Gateway yêu cầu bật CH4; có thao tác xác nhận/tắt báo động và ghi log | Laptop Web App | **`N06`** | +1.0 |
| **FR-12** | **ROI theo lịch:** Vẽ/sửa polygon vùng cấm trên website, cấu hình lịch có hiệu lực theo ngày/giờ, bật/tắt giám sát vùng. Lưu cấu hình, phục hồi sau khởi động; hiển thị ROI và trạng thái lịch trên live view. ROI theo lịch độc lập với Armed toàn phòng | Laptop Web App + AI | `T09`, `T10` | *(gộp)* |
| **FR-13** | **Nhất quán trạng thái:** Ghi nguồn lệnh, thời điểm, command_id, kết quả chấp nhận/từ chối và lý do; CoreIOT/website dùng trạng thái relay xác nhận, không coi thao tác bấm nút là thực thi thành công. Cấu hình qua Gateway được lưu và phản hồi lại cloud nếu hỗ trợ chỉnh từ xa | Gateway + Node 2 + CoreIOT | `T08`, `T10`, `T15` | *(gộp)* |

### 5.1. Phân công quyết định và ưu tiên điều khiển

- **Node 1:** chỉ đo, phân mức LED và gửi hai luồng; không xử lý camera hay quyết định lịch vận hành.
- **Node 2:** quyết định đầu ra cuối cùng. Bảo vệ nhiệt/ẩm **luôn có hiệu lực**, không đợi Gateway mất kết nối: quạt bắt buộc ON khi quá nhiệt, hút ẩm bắt buộc ON khi quá ẩm. Các lệnh từ MQTT/web nhúng không được vượt khóa này.
- **Gateway:** chủ trì logic Auto theo người/lịch và tiếp nhận yêu cầu Manual từ cả hai giao diện; mọi lệnh tác động thiết bị đi qua Node 2. Trong Manual, luật tiện nghi không ghi đè yêu cầu người dùng; bảo vệ và giám sát an ninh vẫn có hiệu lực.
- **CoreIOT:** nhận/lưu dữ liệu, dashboard từ xa, RuleChain quản lý alarm và email. Không ra các lệnh Auto trùng với Gateway. Yêu cầu người dùng từ CoreIOT đi qua cùng đường kiểm tra/phân quyền điều khiển tại Gateway.
- **CH4:** phục vụ an ninh; khi sự kiện đã xác nhận thì bật báo động, người dùng có thể xác nhận/tắt và thao tác được ghi log. Không xem CH4 là thiết bị tiện nghi tắt theo lịch phòng.
- **Auto/Manual** và **Armed/Disarmed** là hai trục độc lập; làm mát Manual không vô hiệu bảo vệ an ninh. Khi đổi chế độ hoặc nhận các yêu cầu khác nhau, Gateway xử lý tuần tự, ghi kết quả và đồng bộ trạng thái; yêu cầu trực tiếp trên web Node 2 phải được báo lại Gateway khi có kết nối. Trong Auto, thao tác thủ công thiết bị tiện nghi yêu cầu chuyển sang Manual để tránh bị luật Auto ghi đè ngay sau đó; khóa bảo vệ vẫn giữ ưu tiên.

| Bảo vệ tại Node 2 | Yêu cầu Gateway | Kết quả quạt/hút ẩm |
|---|---|---|
| Đang vượt ngưỡng bảo vệ | OFF | ON; báo bị chặn bởi bảo vệ |
| Đang vượt ngưỡng bảo vệ | ON | ON |
| An toàn, dữ liệu còn mới | ON | ON theo yêu cầu |
| An toàn, dữ liệu còn mới | OFF | OFF |

Không vượt ngưỡng nghĩa là **không ép bật**, không phải bắt buộc OFF. Dùng hysteresis: mặc định đề xuất bật quạt khi > 32°C, nhả khóa khi < 30°C; bật hút ẩm khi > 80%, nhả khi < 75%. Trong vùng giữa hai ngưỡng giữ trạng thái khóa trước đó; cấu hình chính thức được kiểm chứng bằng thử nghiệm.

Gateway gửi heartbeat; Node 2 đánh dấu Gateway mất liên lạc khi quá timeout cấu hình và bỏ yêu cầu vận hành hết hạn. Mặc định đề xuất: heartbeat 2s, timeout 10s; số đo ESP-NOW quá 10s được coi là stale. Khi stale không suy diễn môi trường an toàn: bật CH1/CH3 theo chính sách bảo thủ cho tải demo, báo lỗi cảm biến; trước triển khai tải thật phải đánh giá lại chính sách này. Khi kết nối trở lại, đọc trạng thái thực tế, đánh giá luật hiện tại và phát lệnh mới; không phát lại lệnh đã hết hạn.

### 5.2. Phạm vi giao diện, dữ liệu và giả định

| Thành phần | Phạm vi chính |
|---|---|
| CoreIOT dashboard | Lịch sử/biểu đồ nhiệt-ẩm, trạng thái relay, số người/sự kiện tổng hợp, điều khiển từ xa, alarm và email |
| Website trên laptop | Live camera, log/biểu đồ người, snapshot và sự kiện, ROI/lịch, Auto/Manual, Armed/Disarmed, giám sát và điều khiển local |
| Website nhúng Node 2 | Số đo ESP-NOW gần nhất, trạng thái đầu ra/khóa bảo vệ, điều khiển trực tiếp khi LAN còn hoạt động |

- CoreIOT và web local có thể cùng cung cấp điều khiển; đây là hai điểm truy cập chung trạng thái, không phải hai bộ điều khiển tự động độc lập. Gateway lưu cấu hình vận hành; Node 2 lưu cấu hình bảo vệ cần để tự chạy khi Gateway tắt.
- **Camera chỉ đo số người trong vùng quan sát.** Bố trí camera bao quát khu vực demo; không tuyên bố đếm chính xác toàn phòng nếu có góc khuất. Không dùng `people_count = 0` để suy ra trống khi camera lỗi/stale; hoãn tự tắt theo người và báo trạng thái không xác định.
- Lưu camera gồm **số người theo thời gian, sự kiện và snapshot**, không ghi video liên tục trong phạm vi lõi. Snapshot không có khi camera lỗi; vẫn ghi sự kiện cùng lý do thiếu ảnh. Lưu dữ liệu local vào SQLite/thư mục ảnh; email là kênh cảnh báo chính, cần kiểm tra cấu hình gửi mail/quyền CoreIOT trước khi triển khai.
- Mục tiêu email < 5s là mục tiêu đo khi mạng/dịch vụ bình thường, không phải cam kết giao thư. Giữ sự kiện chưa đồng bộ trong local store; khi reconnect gửi bù theo event_id/thời điểm gốc, đánh dấu sự kiện trễ và chống trùng, tránh gửi email lặp hàng loạt.

---

## 6. Bảng Tự đánh giá điểm số dự kiến

### 6.1. Thành phần Công nghệ (Tối đa 8.0 điểm)

| Mã | Thành phần công nghệ | Điểm | Dự kiến thực hiện | Bảo hiểm |
|---|---|---:|:---:|---|
| `T06` | Giao tiếp không dây ESP-NOW (Node 1 → Node 2 + Local Fail-Safe) | 1.5 | **Yes** | Chính |
| `T07` | On-device Web Server tự xây dựng trên Node 2 | 1.0 | **Yes** | Chính |
| `T08` | Local IoT Gateway trên Laptop tổng hợp dữ liệu & phân phối RPC | 1.0 | **Yes** | Chính |
| `T09` | AI trên Local IoT Gateway (YOLO OpenVINO đếm người & đột nhập) | 1.0 | **Yes** | Chính |
| `T10` | Giao diện giám sát & điều khiển trên Local IoT Gateway | 1.0 | **Yes** | Chính |
| `T11` | CoreIOT Template & Dashboard giám sát, điều khiển từ xa | 1.0 | **Yes** | Chính |
| `T12` | CoreIOT RuleChain phát triển tính năng thông minh | 1.0 | **Yes** | Chính |
| `T13` | Gửi email cảnh báo theo ngưỡng/sự kiện qua CoreIOT | 0.5 | **Yes** | Chính |
| `T15` | IoT Gateway trên CoreIOT đồng bộ với Local IoT Gateway | 2.0 | **Yes** | Chính *(GV đã duyệt)* |
| **Tổng** | **10.0 / 8.0** *(dư 2.0 điểm bảo hiểm)* | **10.0** | — | **Khóa trần 8.0 / 8.0** |

### 6.2. Tính năng Nâng cao (Tối đa 1.0 điểm)

| Mã | Tính năng nâng cao | Điểm | Dự kiến thực hiện | Ghi chú |
|---|---|---:|:---:|---|
| `N06` | Custom-designed dashboard phát hiện và ghi nhận sự kiện (kèm ảnh snapshot) | 1.0 | **Yes** | Gộp chung Web App `T10` *(GV đã duyệt)* |
| **Tổng** | **1.0 / 1.0** | **1.0** | — | **Khóa trần 1.0 / 1.0** |

### 6.3. Tổng kết điểm đồ án
$$\text{Điểm dự kiến} = \min\bigl(10,\ \min(8,\ 10.0) + 2.0 + \min(1,\ 1.0)\bigr) = \min(10,\ 11.0) = \mathbf{10.0 / 10.0}$$

Đây là **điểm mục tiêu**, không phải điểm đã đạt. Mỗi mã chỉ được tính khi có triển khai và minh chứng; mức hoàn thành và điểm cuối cùng do GV đánh giá. ON/OFF phù hợp phạm vi relay; điều khiển tốc độ quạt không phải điều kiện để nhận các mã trên.

---

## 7. Mục tiêu định lượng & Kế hoạch Đo đạc / Kiểm thử (Chương 4)

Các chỉ tiêu độ trễ được đo lặp lại **20–30 lần**; phép đo mất gói dùng số lượng riêng dưới đây. Ghi timestamp và sample_id/command_id/event_id ra CSV để tính Mean, Min, Max. Đồng bộ hoặc hiệu chỉnh đồng hồ trước khi so sánh timestamp giữa thiết bị; không trừ trực tiếp các giá trị uptime khác gốc.

| STT | Chỉ tiêu đo đạc | Kịch bản kiểm thử | Mục tiêu |
|---:|---|---|---|
| 1 | **Độ trễ End-to-End** (Node 1 → Gateway → CoreIOT) | Đối chiếu cùng sample_id từ lúc có mẫu đến lúc CoreIOT ghi nhận; báo riêng ảnh hưởng chu kỳ lấy mẫu 2s | **< 2000 ms** |
| 2 | **Độ trễ điều khiển** (CoreIOT / Web App → Node 2) | Thực hiện ON/OFF CH1–CH3 và kích hoạt/xác nhận báo động CH4; đo từ phát yêu cầu đến phản hồi đầu ra đã áp dụng, ghi cả lệnh bị bảo vệ từ chối | **< 1500 ms** với lệnh hợp lệ |
| 3 | **Tỷ lệ mất gói ESP-NOW (`T06`)** | Đặt Node 1 cách Node 2 ở 2m, 5m, 10m (mỗi mức 100 gói) | **< 2%** |
| 4 | **Thời gian phản hồi bảo vệ tại chỗ** | Tắt Gateway, sau đó thử riêng router tắt; đo từ nhận gói ESP-NOW hợp lệ vượt ngưỡng đến kích đầu ra relay. Đo riêng từ biến đổi môi trường đến tác động, không gộp với mục tiêu 500 ms | **< 500 ms** từ nhận gói; độ trễ vật lý gồm thêm lấy mẫu/cảm biến |
| 5 | **Hiệu năng Edge Vision AI (`T09`)** | Chạy YOLO OpenVINO trên video test chuẩn + camera thật (20–30 lượt ra vào/vùng cấm); lập Confusion Matrix | Accuracy **> 90%**, tốc độ **≥ 10 FPS** |
| 6 | **Độ trễ email (`T13`)** | Từ sự kiện đã xác nhận đến thư tới hộp thư, khi Internet/CoreIOT/mail hoạt động; báo riêng thời gian xác nhận AI 2s và độ trễ nhà cung cấp email | Mục tiêu **< 5 giây**, báo số đo thực tế |
| 7 | **Ưu tiên điều khiển** | Khi quá nhiệt gửi OFF từ web local, CoreIOT và web Node 2; sau đó đưa nhiệt xuống dưới ngưỡng nhả khóa và thử lại | Khóa bảo vệ được giữ; UI nhận trạng thái/lý do đúng; không bật/tắt liên tục gần ngưỡng |
| 8 | **Lịch và ROI** | Đặt lịch gần thời điểm demo; vào/ra ROI trước và trong khung có hiệu lực; khởi động lại Gateway; kiểm thử Armed độc lập Auto/Manual | Lịch/ROI được lưu, đúng hiệu lực; không tự tắt theo lịch trong Manual |
| 9 | **Dữ liệu hết hạn / khôi phục** | Rút camera, tắt Node 1, ngắt MQTT rồi kết nối lại; thử gửi lệnh cũ | Camera không bị hiểu là phòng trống; Node 2 báo stale và áp dụng chính sách; bỏ lệnh hết hạn, đồng bộ trạng thái trước lệnh mới |

---

## 8. Chiến lược Dev Mockup tại nhà → Demo thật tại lab

Vì thiết bị lab mượn và trả cuối ngày, nhóm tách làm 2 chế độ chạy chung một codebase:

1. **Chế độ Mockup tại nhà (không cần mạch lab):**
   - Chạy script `gateway/mock_nodes.py` với hai vai trò riêng: Node 1 publish telemetry cảm biến trực tiếp; Node 2 subscribe lệnh và publish trạng thái/lý do. Giả lập bảo vệ, cảm biến stale, gateway timeout và lệnh xung đột bằng cùng schema dự kiến của firmware.
   - Chạy Mosquitto trên laptop; thử publish/subscribe ở localhost trước, sau đó cấu hình listener LAN có xác thực và quyền topic phù hợp khi kết nối board. Chỉ cho phép cổng MQTT trong mạng demo cần dùng, không mở broker trực tiếp ra Internet.
   - Chuyển cấu hình `VIDEO_SOURCE="samples/lab_test.mp4"` trong AI Engine để chạy lặp lại clip có người ra vào nhằm test đủ kịch bản: đếm người, vùng cấm ROI, quá tải giờ cao điểm, hẹn giờ tắt phòng và lưu ảnh snapshot `N06`.
2. **Chế độ Tích hợp & Demo thật tại lab:**
   - Nạp firmware thật lên `Node 1 (YoloUNO)` và `Node 2 (ESP32 4-Relay)`.
   - Đổi `VIDEO_SOURCE=0` (Webcam thật hoặc IP Camera điện thoại), chạy bộ kịch bản đo Chương 4 lấy số liệu thực tế và quay video demo **5–10 phút** thể hiện đủ từng mã `T06–T13, T15, N06`.

### 8.1. Chuẩn bị trước khi triển khai

- **Laptop:** VS Code, Git, Python virtual environment, Mosquitto, bộ công cụ firmware phù hợp; webcam hoạt động, tải sẵn thư viện/model/video mẫu. Khởi động web local bằng địa chỉ như `http://localhost:8000`; laptop phải chạy để có AI/web/gateway.
- **Tài khoản:** CoreIOT có quyền tạo gateway/device/dashboard/RuleChain; kiểm tra khả năng cấu hình email. Token/mật khẩu lưu trong cấu hình riêng không commit.
- **Hardware:** mượn hai board, DHT20/Grove, đúng nguồn và cáp USB dữ liệu; xác minh chân relay trước khi nạp firmware. Bốn đầu ra demo: quạt DC, đèn, đèn đại diện hút ẩm, đèn báo động; ghi rõ tải mô phỏng.
- **Mạng:** router 2.4 GHz có thể đặt kênh cố định, cho phép thiết bị LAN giao tiếp, ngắt WAN riêng mà không tắt Wi-Fi. Nếu dùng camera IP thì camera phải còn truy cập được trong LAN khi mất Internet.
- **Thứ tự triển khai:** chốt topic/schema và ưu tiên → mock + Mosquitto → Node 1/Node 2 và một vòng điều khiển có xác nhận → bảo vệ ESP-NOW và mất kết nối → CoreIOT → camera AI → web/lịch/ROI/log → đo toàn hệ thống. Không coi mock là minh chứng cho độ tin cậy ESP-NOW thật.

### 8.2. Kịch bản demo phân biệt Internet, LAN và ESP-NOW

| Bước | Thao tác | Kết quả cần chứng minh |
|---|---|---|
| 1. Bình thường | Kết nối hai board và laptop vào router; mở CoreIOT và website local | Có số đo, live camera, ON/OFF có trạng thái xác nhận, sự kiện/email |
| 2. Mất Internet | Rút dây WAN/Internet hoặc ngắt uplink; giữ nguồn và Wi-Fi router | Gateway báo mất cloud; MQTT LAN vẫn chạy, web local điều khiển đèn, AI/log local vẫn hoạt động; không kỳ vọng email mới |
| 3. Khôi phục Internet | Kết nối lại WAN | Gateway reconnect, tiếp tục đồng bộ và xử lý sự kiện chờ với chống trùng/nhãn trễ |
| 4. Gateway ngừng | Dừng dịch vụ Gateway/Mosquitto/AI; giữ router và nguồn board | Mất camera AI/điều khiển từ gateway; ESP-NOW và bảo vệ relay tiếp tục. Dùng trình duyệt thiết bị khác vào web Node 2 để kiểm tra T07 |
| 5. Router mất nguồn | Bật lại gateway nếu cần, sau đó tắt router nhưng giữ hai board có nguồn | Mất đường MQTT LAN, website laptop không điều khiển relay được; số đo ESP-NOW vẫn kích bảo vệ với kênh/radio được duy trì |
| 6. Khôi phục | Bật lại router/dịch vụ, chờ reconnect | Đồng bộ trạng thái thực tế, không chạy lệnh cũ; kiểm tra không gián đoạn bảo vệ khi reconnect |

Có thể hạ ngưỡng thử nghiệm gần môi trường hiện tại để kích relay, phải hiển thị rõ cấu hình demo và khôi phục sau thử. Lưu log trước/sau từng thao tác, không dùng dữ liệu retained cũ để chứng minh kết nối còn sống. Ưu tiên webcam laptop cho phép thử mất mạng để tránh phụ thuộc camera IP.

---

## 9. Cấu trúc thư mục mã nguồn đề xuất (Khớp Chương 6 Template)

```text
iot-smart-lab/
├── firmware/
│   ├── node1_yolouno_env/      # DHT20 + LED RGB + MQTT telemetry + ESP-NOW sender (T06)
│   └── node2_relay_bridge/     # Giữ tên thư mục; relay + safety + MQTT state/command + web (T06, T07)
├── gateway/
│   ├── main.py                 # Khởi tạo/wiring module và vòng đời ứng dụng
│   ├── config.py               # Đọc/kiểm tra cấu hình
│   ├── transport/
│   │   ├── local_mqtt.py       # MQTT với Node 1/Node 2
│   │   └── coreiot.py          # ThingsBoard Gateway MQTT API (T08, T15)
│   ├── vision/
│   │   └── detector.py         # Camera + YOLO OpenVINO (T09)
│   ├── services/
│   │   ├── automation.py       # Luật vận hành theo người/nhiệt/ẩm
│   │   ├── commands.py         # Yêu cầu điều khiển và phản hồi
│   │   ├── scheduler.py        # Lịch hoạt động và ROI theo lịch
│   │   ├── events.py           # Sự kiện, snapshot, chống trùng
│   │   └── cloud_sync.py       # Gửi dữ liệu/mục chờ lên CoreIOT
│   ├── storage/
│   │   ├── database.py         # Kết nối SQLite, transaction
│   │   ├── repositories.py     # Thao tác dữ liệu cho services
│   │   └── migrations/         # Phiên bản schema
│   ├── web/
│   │   ├── api.py              # FastAPI và live view (T10, N06)
│   │   └── static/             # Giao diện dashboard
│   ├── mock_nodes.py           # Giả lập Node 1/Node 2 cùng schema
│   └── config.yaml.example     # Không chứa token/password thật
├── data/                       # SQLite + snapshots lúc chạy, không commit dữ liệu thật
├── coreiot/
│   ├── dashboard.json          # Export Dashboard CoreIOT (T11)
│   └── rulechain.json          # Export RuleChain alarm + Email Alert (T12, T13)
├── docs/                       # Sơ đồ kiến trúc, ảnh chụp minh chứng, số liệu đo Chương 4
└── README.md                   # Hướng dẫn cài đặt, nạp firmware và chạy hệ thống
```

---

## 10. Phân công công việc & Lịch trình thực hiện

### 10.1. Phân công nhóm 3 thành viên

| Thành viên | Nhiệm vụ chính | Mã CN phụ trách | Tỷ lệ |
|---|---|---|---:|
| **Thành viên 1** *(Firmware & Phần cứng)* | Node 1: DHT20 + LED RGB + MQTT trực tiếp + ESP-NOW; Node 2: relay, bảo vệ luôn hiệu lực/hysteresis/stale, MQTT lệnh/trạng thái, web nhúng; xác minh nguồn/GPIO và đo mất gói khi Wi-Fi/ESP-NOW đồng thời | `T06`, `T07` | **33%** |
| **Thành viên 2** *(Gateway & Vision AI)* | Cài đặt Mosquitto Broker; Python Local Gateway đồng bộ CoreIOT (`ThingsBoard Gateway MQTT API`); xây dựng module YOLO OpenVINO (đếm người, vùng cấm ROI, Armed Mode); viết `mock_nodes.py`; đo FPS & Confusion Matrix | `T08`, `T09`, `T15` | **34%** |
| **Thành viên 3** *(Web App & CoreIOT)* | Web App: camera/log/snapshot/CSV, điều khiển có xác nhận, lịch hoạt động và ROI theo lịch, Auto/Manual độc lập Armed; CoreIOT: lưu/biểu đồ, dashboard từ xa, RuleChain alarm và email; dựng demo bình thường/mất WAN/mất Gateway/mất router | `T10`, `T11`, `T12`, `T13`, `N06` | **33%** |

### 10.2. Lịch trình theo mốc của môn học
- **Tuần 10–11:** Chốt đề tài, tạo repo GitHub, phân nhánh làm việc cho 3 thành viên.
- **Tuần 11–12:** Hoàn thành bản Mockup chạy trên Laptop (`mock_nodes.py` + `Gateway` + `YOLO` + `Web App` + `CoreIOT`).
- **Tuần 12–13:** Trình bày đề xuất tại lớp (nếu cần), xác nhận cuối với GV.
- **Tuần 13–14:** Mượn 2 mạch ở lab (301B9/812H6), nạp firmware `Node 1` & `Node 2`, tích hợp toàn hệ thống.
- **Tuần 15:** Chạy kịch bản đo số liệu thực tế Chương 4, xuất biểu đồ và quay video demo (5–10 phút).
- **Tuần 16:** Hoàn thiện báo cáo `[ClassCode]_[GroupCode]_IoTReport.pdf` theo mẫu, kiểm tra commit GitHub và nộp LMS.

---

## 11. Hướng mở rộng sau (Future Work — Mục 5.3 Báo cáo)

Các tính năng không đưa vào phạm vi lõi để giữ hệ thống gọn, ổn định nhưng có thể phát triển tiếp:
- **`N02` (Voice – Audio):** Tích hợp loa phát cảnh báo TTS khi có đột nhập/quá giờ và điều khiển thiết bị bằng giọng nói trên Web App.
- **`N04` (AI trên GPU thiết bị):** Chạy và benchmark YOLO OpenVINO trên Intel iGPU / NPU hoặc NVIDIA Jetson.
- **`N07` (Self-deployed ThingsBoard):** Triển khai ThingsBoard Community Edition cục bộ bằng Docker làm server dự phòng khi mất Internet.
- **`T14` (OTA Firmware Update):** Cập nhật firmware từ xa cho Node 1 & Node 2 qua CoreIOT.
- **Triển khai thực tế:** Chuyển Gateway từ Laptop sang **Mini PC / Raspberry Pi** gắn cố định; đấu nối tải điện 220V thực tế (quạt, đèn, máy hút ẩm, còi báo) qua mạch Relay cách ly.

---

## 12. Checklist nghiệm thu trước khi nộp bài

- [ ] **GitHub Repository:** Công khai hoặc cấp quyền cho GV (`nguyenhoahung@hcmut.edu.vn`), có `README.md` đầy đủ, không lộ token/mật khẩu thật, lịch sử commit thể hiện đóng góp đều của cả 3 thành viên.
- [ ] **Video Demo (5–10 phút):** Quay phần cứng thật + thao tác thực tế chứng minh đủ 10 mã (`T06, T07, T08, T09, T10, T11, T12, T13, T15, N06`), gắn link vào báo cáo.
- [ ] **Kiến trúc hai luồng:** Xác nhận Node 1 gửi MQTT trực tiếp tới Gateway và ESP-NOW tới Node 2; relay không publish trùng telemetry cảm biến.
- [ ] **Điều khiển nhất quán:** Kiểm tra lệnh OFF bị bảo vệ chặn, trạng thái/lý do phản hồi đúng trên web/CoreIOT, không thực thi lệnh cũ sau reconnect.
- [ ] **Sự cố và camera:** Demo mất WAN riêng với mất router/Gateway; camera lỗi không bị coi là phòng trống; lịch/ROI được phục hồi sau khởi động.
- [ ] **Email và lưu trữ:** Đo cảnh báo email thực tế, chống trùng sự kiện, xem lịch sử CoreIOT và snapshot/log/CSV local; ghi rõ giới hạn camera và tải mô phỏng.
- [ ] **Báo cáo PDF (`[ClassCode]_[GroupCode]_IoTReport.pdf`):** Đúng mẫu `IoTReport_Template.docx`, có đủ Bảng phân công, Bảng tự đánh giá kèm timestamp video/ảnh minh chứng, **≥ 5 tài liệu tham khảo IEEE**, và mục khai báo mức độ sử dụng công cụ AI ở Phụ lục.
