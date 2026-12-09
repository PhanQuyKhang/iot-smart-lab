"""Composition root: the only place that constructs and wires concrete adapters."""
from contextlib import asynccontextmanager
import logging
import threading
import time
from .config import Settings
from .application.service import GatewayService
from .application.ports import NullBus
from .infrastructure.sqlite_events import EventStore
from .presentation.http import build_http_app

log = logging.getLogger(__name__)


class Runtime:
    def __init__(self, config, gateway):
        from .infrastructure.mqtt_transport import MqttTransport
        from .infrastructure.yolo_vision import VisionWorker
        self.gateway, self.config = gateway, config
        self.stop_event = threading.Event()
        self.mqtt = MqttTransport(config, gateway)
        gateway.bind_bus(self.mqtt)
        self.vision = VisionWorker(config.vision, gateway) if config.vision.enabled else None
        self.error = None
        self.thread = threading.Thread(target=self.loop, daemon=True, name="gateway-policy")

    def loop(self):
        last_prune = time.monotonic()
        while not self.stop_event.wait(.1):
            try:
                self.gateway.tick()
                if time.monotonic()-last_prune > 3600:
                    self.gateway.maintain_events()
                    last_prune = time.monotonic()
                self.error = None
            except Exception as error:
                self.error = type(error).__name__
                log.exception("Gateway tick failed")

    def start(self):
        self.mqtt.start()
        self.thread.start()
        if self.vision:
            self.vision.start()

    def stop(self):
        self.stop_event.set()
        self.thread.join(timeout=3)
        if self.vision:
            self.vision.stop()
        self.mqtt.stop()



def create_app(config=None, gateway=None, start_workers=True):
    config = config or Settings()
    owns_store = gateway is None
    if gateway is None:
        store = EventStore(config.storage.directory, config.storage.max_events, config.storage.retention_days)
        gateway = GatewayService(NullBus(), store=store)
    runtime = Runtime(config, gateway) if start_workers else None

    @asynccontextmanager
    async def lifespan(app):
        try:
            if runtime:
                runtime.start()
            yield
        finally:
            if runtime:
                runtime.stop()
            if owns_store:
                gateway.close()

    app = build_http_app(config, gateway, lifespan, worker_error=lambda: runtime.error if runtime else None)
    app.state.runtime = runtime
    return app
