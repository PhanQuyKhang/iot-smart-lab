"""Configuration is resolved relative to the YAML file, never the shell directory."""
import os
from pathlib import Path
import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator


class Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Broker(Section):
    host: str = "localhost"
    port: int = Field(default=1883, ge=1, le=65535)
    username: str = ""
    password: str = ""
    tls: bool = False


class Cloud(Section):
    enabled: bool = False
    host: str = "app.coreiot.io"
    port: int = Field(default=1883, ge=1, le=65535)
    access_token: str = ""
    tls: bool = False


class Vision(Section):
    enabled: bool = True
    video_source: int | str = 0
    model: str = "yolo11s.pt"
    confidence: float = Field(default=.45, gt=0, lt=1)
    image_size: int = Field(default=640, ge=128, le=1920)
    device: str = "cpu"
    loop_video: bool = True
    simulation: bool = False

    @model_validator(mode="after")
    def source_mode(self):
        if self.enabled and self.simulation:
            raise ValueError("Choose camera OR MQTT simulation, not both")
        return self


class Web(Section):
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    username: str = "admin"
    password: str = ""


class Storage(Section):
    directory: str = "data"
    max_events: int = Field(default=10000, ge=100, le=1000000)
    retention_days: int = Field(default=30, ge=1, le=3650)


class Settings(Section):
    local_mqtt: Broker = Field(default_factory=Broker)
    coreiot: Cloud = Field(default_factory=Cloud)
    vision: Vision = Field(default_factory=Vision)
    web: Web = Field(default_factory=Web)
    storage: Storage = Field(default_factory=Storage)

    @model_validator(mode="after")
    def credentials(self):
        if self.coreiot.enabled and (not self.coreiot.access_token or self.coreiot.access_token.startswith("PUT_")):
            raise ValueError("CoreIOT enabled: configure its gateway access token")
        if self.web.host not in ("127.0.0.1", "localhost", "::1") and len(self.web.password) < 8:
            raise ValueError("LAN web access requires web.password with at least 8 characters")
        return self


def load_config(path=None):
    path = Path(path or Path(__file__).with_name("config.yaml")).resolve()
    if not path.is_file():
        raise ValueError(f"Missing {path}; copy config.yaml.example first")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        location = f" at line {mark.line+1}, column {mark.column+1}" if mark else ""
        raise ValueError("Invalid YAML" + location) from None
    if not isinstance(raw, dict):
        raise ValueError("Configuration must be a YAML object")
    for section, key, variable in (("coreiot", "access_token", "COREIOT_TOKEN"),
                                   ("web", "password", "GATEWAY_WEB_PASSWORD"),
                                   ("local_mqtt", "password", "LOCAL_MQTT_PASSWORD")):
        if variable in os.environ:
            raw.setdefault(section, {})[key] = os.environ[variable]
    settings = Settings.model_validate(raw)
    settings.storage.directory = str((path.parent / settings.storage.directory).resolve())
    source = settings.vision.video_source
    if isinstance(source, str) and "://" not in source:
        settings.vision.video_source = str((path.parent / source).resolve())
    model = Path(settings.vision.model)
    # Put downloaded weights in the gateway directory, not an arbitrary working directory.
    settings.vision.model = str((path.parent / model).resolve())
    return settings
