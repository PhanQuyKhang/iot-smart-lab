# Gateway architecture and module boundaries

## Kiểu kiến trúc

Gateway dùng **modular monolith theo layered architecture**, kết hợp **ports/adapters**
ở ranh giới giao tiếp. Toàn bộ chạy trong một process Python trên laptop; worker
camera và MQTT là các thread trong process này. Không cần triển khai microservices.

Việc chia layer kiểm soát hướng phụ thuộc. Việc chia module xác định nơi chịu trách
nhiệm cho từng công việc. Tạo nhiều file nhưng để API truy cập database hoặc để luật
quạt phụ thuộc MQTT vẫn chưa đạt ranh giới này.

## Cấu trúc hiện tại

```text
gateway/
  main.py                         CLI
  bootstrap.py                    composition root, lifecycle và worker runtime
  config.py                       cấu hình khởi động
  domain/
    fan.py                        luật H/C, baseline, timer, manual hold
    commands.py                   kiểm tra lệnh và ngưỡng relay
  application/
    service.py                    use cases, điều phối trạng thái/lệnh/Armed
    ports.py                      hợp đồng MessageBus và EventRepository
  infrastructure/
    mqtt_protocol.py              topic, JSON, CoreIOT Gateway MQTT envelopes
    mqtt_transport.py             Paho, kết nối, callback, publish/subscribe
    yolo_vision.py                OpenCV capture, YOLO inference, JPEG
    sqlite_events.py              SQLite, snapshot files, retention
  presentation/
    http.py                       HTTP routing, auth, mã lỗi, stream response
    schemas.py                    HTTP request DTOs và validation
  static/                         HTML/CSS/JS của web local
  tests/                          kiểm thử hành vi, tích hợp và ranh giới kiến trúc
```

Các file cũ `app.py`, `engine.py`, `automation.py`, `storage.py`, `transport.py`,
`vision.py` chỉ còn làm lớp tương thích cho script/test đã dùng đường dẫn import cũ.
Không đặt tính năng mới ở đây. Production khởi tạo `GatewayService` qua bootstrap;
`engine.Gateway` là facade tương thích cho các test giao thức cũ.

## Trách nhiệm và điều bị cấm

| Layer/module | Được làm | Không được làm |
|---|---|---|
| Domain | Tính H/C/F, timer, baseline, kiểm tra điều kiện lệnh | Import FastAPI, Paho, SQLite, OpenCV; biết MQTT topic hoặc HTTP route |
| Application | Nhận đầu vào đã giải mã; điều phối lệnh, ACK, timeout, retry, manual hold, Armed và sự kiện | Mở socket, gọi YOLO, viết SQL hoặc trả HTTP response |
| MQTT adapter | Giải mã JSON/topic thành lời gọi use case; ánh xạ kết quả ra giao thức CoreIOT/Node 2 | Tự quyết định H/C hoặc sửa trực tiếp state/cache bên trong service |
| Vision adapter | Lấy frame mới nhất, đếm người, gửi timestamp/count/JPEG hoặc lỗi vào service | Quyết định quạt, Armed hay bật relay |
| Event repository | Ghi/đọc SQLite và snapshot, dọn dữ liệu | Tự tạo quyết định điều khiển hoặc gọi MQTT |
| HTTP presentation | Xác thực, validation DTO, gọi use case, ánh xạ kết quả HTTP | Đọc `service.store`/`commands`, viết SQL, publish MQTT trực tiếp |
| Bootstrap | Khởi tạo implementation cụ thể, inject dependencies, start/stop worker | Chứa luật quạt hoặc logic xác nhận xâm nhập |

Application đang giữ quy trình điều phối thiết bị trong một service chung để dùng
cùng khóa đồng bộ và cùng nguồn trạng thái. Nó theo dõi token thiết bị, ID lệnh,
trạng thái xác nhận và cache RPC vì đây là quy trình thực thi lệnh. Việc nối các
trường này vào MQTT topic/JSON wire envelope thuộc adapter. `FanPolicy` là state
machine riêng, có thể chạy bằng đồng hồ giả mà không cần MQTT, camera hay database.

## Hướng phụ thuộc

```text
presentation ------> application ------> domain
infrastructure ----> application ports
infrastructure ----> domain (nếu cần kiểu/validation chung)

bootstrap ---------> các implementation để khởi tạo và nối chúng
```

Application sở hữu hai outbound ports:

- `MessageBus`: gửi telemetry, thông báo thiết bị, trả RPC và gửi lệnh relay.
  `MqttTransport`/`MqttBus` hiện thực bằng Paho và giao thức MQTT.
- `EventRepository`: thêm/tìm sự kiện, lấy snapshot và dọn dữ liệu.
  `EventStore` hiện thực bằng SQLite và filesystem.

Đây là Python `Protocol`; application không import implementation cụ thể. Trong
test có thể inject một bus bộ nhớ và bỏ database. Presentation và adapter gọi các
use case như `submit`, `ingest_environment`, `ingest_relay`, `ingest_response`,
`on_vision`, `set_armed`, `clear_intrusion`, `command_status`, `list_events` và
`latest_frame`. Service chịu trách nhiệm đồng bộ, adapter không lấy khóa của service.

## Các luồng chính

**Dữ liệu nhiệt/ẩm:** Node 1 → MQTT adapter giải mã → application kiểm tra độ mới/
thứ tự → domain đánh giá nhu cầu → application tạo ý định điều khiển → MessageBus
port → MQTT adapter → Node 2. Node 2 tự áp dụng khóa bảo vệ trước khi ghi GPIO.

**Điều khiển tay:** Web gọi HTTP adapter, CoreIOT gọi MQTT adapter; cả hai đi qua
`GatewayService.submit`. ACK và metadata telemetry trở lại application để xác nhận
và ghi sự kiện. HTTP 202 chỉ là tiếp nhận, chưa có nghĩa relay đã áp dụng.

**Camera:** Vision adapter → application nhận count/timestamp/JPEG → domain xử lý
nhu cầu đông người; application xử lý Armed/xâm nhập → EventRepository lưu sự kiện
và snapshot; MessageBus chuyển telemetry/cảnh báo lên CoreIOT.

**Lịch sử:** HTTP adapter → application query → EventRepository → SQLite. Web không
truy vấn SQL và không giữ kết nối SQLite.

## Kiểm soát ranh giới

`gateway/tests/test_architecture.py` kiểm tra import graph, chặn framework trong
domain/application, chặn adapter/API truy cập trực tiếp store/cache/khóa của service,
và kiểm thử một luồng điều khiển với bus bộ nhớ. Các tests hành vi và Mosquitto
integration tiếp tục xác minh chức năng sau refactor.

```powershell
.venv\Scripts\python -m unittest discover -s gateway/tests -v
```

Không thay đổi vai trò YoloUNO, bảo vệ Node 2 hoặc RuleChain CoreIOT trong refactor
này. Các bước kiểm chứng phần cứng và cloud thật vẫn cần thực hiện riêng.
