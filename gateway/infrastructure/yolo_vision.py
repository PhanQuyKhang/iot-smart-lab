"""Latest-frame capture + YOLO inference, isolated from MQTT and the API."""
import logging
from pathlib import Path
import threading
import time

log = logging.getLogger(__name__)


class VisionWorker:
    def __init__(self, config, gateway):
        self.config, self.gateway = config, gateway
        self.stop_event = threading.Event()
        self.condition = threading.Condition()
        self.latest = None
        self.sequence = 0
        self.threads = []

    def fail(self, reason):
        if self.stop_event.is_set():
            return
        self.gateway.report_vision_failure(reason)

    def capture(self, cv2):
        source = self.config.video_source
        file_source = isinstance(source, str) and Path(source).is_file()
        while not self.stop_event.is_set():
            cap = cv2.VideoCapture(source)
            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            try:
                if not cap.isOpened():
                    self.fail("cannot_open_camera_or_video")
                    self.stop_event.wait(3)
                    continue
                fps = cap.get(cv2.CAP_PROP_FPS) if file_source else 0
                interval = 1 / fps if 0 < fps <= 240 else 1/30
                while not self.stop_event.is_set():
                    started = time.monotonic()
                    ok, frame = cap.read()
                    if not ok:
                        if file_source and self.config.loop_video:
                            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                            self.fail("video_loop_restart")
                            self.stop_event.wait(interval)
                            continue
                        self.fail("camera_read_failed_or_video_ended")
                        break
                    with self.condition:
                        self.sequence += 1
                        self.latest = (self.sequence, started, frame)
                        self.condition.notify_all()
                    # Files play in real time instead of racing through 60 seconds of video.
                    if file_source:
                        self.stop_event.wait(max(0, interval-(time.monotonic()-started)))
            finally:
                cap.release()
            self.stop_event.wait(1)

    def infer(self):
        try:
            import cv2
            from ultralytics import YOLO
            model = YOLO(self.config.model)
            capture = threading.Thread(target=self.capture, args=(cv2,), name="camera-capture", daemon=True)
            self.threads.append(capture)
            capture.start()
            processed = -1
            while not self.stop_event.is_set():
                with self.condition:
                    self.condition.wait_for(lambda: self.stop_event.is_set() or
                                            (self.latest is not None and self.latest[0] != processed), timeout=1)
                    entry = self.latest
                if self.stop_event.is_set():
                    break
                if entry is None or entry[0] == processed:
                    continue
                processed, captured, frame = entry
                result = model.predict(frame, classes=[0], conf=self.config.confidence,
                                       imgsz=self.config.image_size, device=self.config.device, verbose=False)[0]
                if self.stop_event.is_set():
                    break
                if time.monotonic()-captured > 3:
                    self.fail("inference_exceeded_3s_freshness")
                    continue
                annotated = result.plot()
                ok, encoded = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 80])
                self.gateway.on_vision({"people_count": len(result.boxes)}, captured,
                                       encoded.tobytes() if ok else None)
        except Exception as error:
            log.exception("Vision worker stopped")
            self.fail("vision_start_or_inference_failed: " + type(error).__name__)

    def start(self):
        thread = threading.Thread(target=self.infer, name="yolo-inference", daemon=True)
        self.threads.append(thread)
        thread.start()

    def stop(self):
        self.stop_event.set()
        with self.condition:
            self.condition.notify_all()
        for thread in list(self.threads):
            thread.join(timeout=3)
