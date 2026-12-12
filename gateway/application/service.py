"""Application use cases and serialized coordination; no MQTT, HTTP or SQLite imports."""
import json
import re
import threading
import time
import uuid
from ..domain.fan import FanPolicy, number
from ..domain.commands import valid_command
from .ports import MessageBus, EventRepository


class GatewayService:
    def __init__(self, bus: MessageBus, clock=time.monotonic, store: EventRepository | None = None):
        self.lock = threading.RLock()
        self.bus, self.clock = bus, clock
        self.store = store
        self.fan = FanPolicy(self.event)
        self.relay_lease = self.relay_seen_at = None
        self.relay = {}
        self.sensor = {}
        self.last_seen = {}  # device -> clock() of last accepted message; kept across disconnects
        self.boot = None
        self.boots = []
        self.sequence = -1
        self.waiting, self.completed, self.commands = {}, {}, {}
        self.mode_results = {}
        self.command_sequence = 1_000_000_000
        self.armed, self.arm_at, self.intrusion = False, None, False
        self.presence_since, self.presence_triggered = None, False
        self.vision_at, self.vision_count, self.vision_error = None, None, "not_started"
        self.jpeg, self.jpeg_at = None, None
        self.bins = {}
        self.last_closed_bin = int(clock()) - 1
        self.alarm_target = None
        self.retry = {}  # channel -> (last attempt, attempt count, context)
        self.metadata = {}
        self.applied_manual = {}
        self.local_connected = self.cloud_connected = False
        self.environment_alarm = None
        self.event("gateway_started", {"control_initialized": False})

    def event(self, kind, data, snapshot=False):
        if kind == "fan_demand_changed":
            self.retry.pop(1, None)
        if self.store:
            jpeg = self.jpeg if snapshot and self.jpeg_at is not None and self.clock() - self.jpeg_at <= 3 else None
            self.store.add(kind, data, jpeg)

    def bind_bus(self, bus: MessageBus):
        with self.lock:
            self.bus = bus

    def connection_changed(self, connection, connected):
        with self.lock:
            if connection == "local":
                self.local_connected = connected
                if not connected:
                    self.relay_seen_at = self.relay_lease = None
                    self.fan.temperature_at = None
                    self.fan.timers.clear()
            elif connection == "cloud":
                self.cloud_connected = connected
                if connected:
                    # A new remote session can reuse its integer request IDs.
                    for command in self.commands.values():
                        if command["status"] == "pending" and command["rpc"]:
                            command["rpc"] = None
                    self.waiting.clear()
                    self.completed.clear()
                    self.mode_results.clear()
            else:
                raise ValueError("Unknown connection")

    def node_offline(self, device):
        with self.lock:
            if device == "relay_controller":
                self.relay_seen_at = self.relay_lease = None
            elif device == "env_sensor":
                self.fan.temperature_at = None
                self.fan.timers.clear()

    def ingest_environment(self, data):
        with self.lock:
            if self.on_reading(data):
                self.send_cloud("env_sensor", {**self.sensor, "armed": self.armed,
                                                "environment_alarm": self.environment_alarm})

    def ingest_relay(self, data):
        with self.lock:
            self.observe_relay(data)
            self.send_cloud("relay_controller", {k: v for k, v in data.items() if k != "lease"})

    def ingest_response(self, data):
        with self.lock:
            cid = data.get("command_id")
            command = self.commands.get(cid) if isinstance(cid, str) else None
            if command and command["status"] == "pending" and type(data.get("id")) is int and data["id"] == command["id"]:
                for ch in range(1, 5):
                    if type(data.get(f"ch{ch}")) is bool:
                        self.relay[f"ch{ch}"] = data[f"ch{ch}"]
                self.finish(cid, {k: v for k, v in data.items() if k != "id"})

    def command_status(self, command_id):
        with self.lock:
            value = self.commands.get(command_id)
            if value is None:
                return None
            return {k: v for k, v in value.items() if k not in ("lease", "rpc", "started")}

    def list_events(self, kind=None, after=None, before=None, limit=50, offset=0):
        return self.store.list(kind, after, before, limit, offset) if self.store else []

    def count_events(self, kind=None, after=None, before=None):
        return self.store.count(kind, after, before) if self.store else 0

    def snapshot_path(self, name):
        return self.store.snapshot(name) if self.store else None

    def latest_frame(self):
        with self.lock:
            if not self.jpeg or self.jpeg_at is None or self.clock()-self.jpeg_at > 3:
                return None, None
            return self.jpeg_at, self.jpeg

    def report_vision_failure(self, reason):
        with self.lock:
            self.vision_failed(reason)

    def maintain_events(self):
        if self.store:
            self.store.prune()

    def close(self):
        if self.store:
            self.store.close()

    def send_cloud(self, device, values):
        self.bus.telemetry(device, values)

    def announce_devices(self):
        for device in ("env_sensor", "relay_controller", "vision_ai"):
            self.bus.announce_device(device)
        self.report_mode()

    def report_mode(self):
        self.send_cloud("vision_ai", {"armed": self.armed, "arming": self.arm_at is not None,
                                      "intrusion": self.intrusion})
        # The environmental alarm severity also needs to change without a new DHT sample.
        values = {"armed": self.armed}
        if self.fan.fresh_temperature(self.clock()):
            values.update(self.sensor, armed=self.armed, environment_alarm=self.environment_alarm)
        self.send_cloud("env_sensor", values)

    def set_armed(self, armed):
        with self.lock:
            if armed:
                if not self.armed and self.arm_at is None:
                    self.arm_at = self.clock() + 15
                    self.event("arming", {"delay_seconds": 15})
            else:
                self.armed, self.arm_at = False, None
                self.presence_since, self.presence_triggered = None, False
                self.event("disarmed", {})
            self.report_mode()

    def clear_intrusion(self):
        with self.lock:
            self.intrusion = False
            self.alarm_target = False
            self.retry.pop(4, None)
            self.event("alarm_acknowledged", {})
            self.report_mode()
            self.send_wanted()

    def relay_ready(self):
        return self.relay_seen_at is not None and self.clock() - self.relay_seen_at < 4

    def submit(self, method, params, source="local_web", rpc=None):
        with self.lock:
            if not valid_command(method, params):
                return {"success": False, "reason": "invalid_command"}
            if not self.relay_ready():
                return {"success": False, "reason": "relay_not_ready"}
            if sum(c["status"] == "pending" for c in self.commands.values()) >= 32:
                return {"success": False, "reason": "busy"}
            channel = params.get("channel")
            if method == "setRelay" and any(c["status"] == "pending" and
                    c["params"].get("channel") == channel for c in self.commands.values()):
                return {"success": False, "reason": "channel_busy"}
            command_id = uuid.uuid4().hex
            self.command_sequence = (self.command_sequence + 1) % 2147483647
            request_id = rpc[0] if rpc else self.command_sequence
            command = dict(id=request_id, command_id=command_id, method=method, params=dict(params),
                           lease=self.relay_lease, source=source)
            self.commands[command_id] = {**command, "started": self.clock(), "status": "pending", "rpc": rpc}
            if rpc:
                self.waiting[request_id] = (command_id, self.clock(), rpc[1])
            while len(self.commands) > 256:
                finished = next((k for k, c in self.commands.items() if c["status"] != "pending"), None)
                if finished is None:
                    break
                del self.commands[finished]
            self.event("command_requested", {**command, "lease": None, **self.fan.context()})
            self.bus.send_command(command)
            return {"accepted": True, "command_id": command_id, "status": "pending"}

    def finish(self, command_id, result):
        command = self.commands[command_id]
        command.update(status="succeeded" if result.get("success") is True else "failed", result=result)
        rpc = command["rpc"]
        if rpc:
            request_id, fingerprint = rpc
            self.waiting.pop(request_id, None)
            self.remember_result(request_id, fingerprint, result)
            self.bus.reply_rpc({"device": "relay_controller", "id": request_id, "data": result})
        channel, state = command["params"].get("channel"), command["params"].get("state")
        if result.get("success") is True and command["method"] == "setRelay":
            if channel == 1:
                if command["source"] == "gateway_auto":
                    if state and result.get("ch1") is True:
                        self.fan.acknowledged_on(self.clock())
            if command["source"] != "gateway_auto":
                self.manual_applied(channel, command_id, command["source"])
        self.event("command_result", {"command_id": command_id, "source": command["source"], **result})

    def manual_applied(self, channel, cid, source):
        # ACK and the following telemetry describe ONE intention. A later telemetry
        # copy must not re-establish a hold already released by a real F transition.
        key = (channel, cid)
        if key in self.applied_manual:
            return
        self.applied_manual[key] = True
        while len(self.applied_manual) > 256:
            del self.applied_manual[next(iter(self.applied_manual))]
        if channel == 1:
            self.fan.manual()
            self.retry.pop(1, None)
        if channel == 4:
            self.alarm_target = None
        self.event("relay_manual_observed", {"channel": channel, "command_id": cid, "source": source})

    def remember_result(self, request_id, fingerprint, result):
        self.completed[request_id] = (fingerprint, result, self.clock())
        while len(self.completed) > 128:
            del self.completed[next(iter(self.completed))]

    def expire_pending(self):
        now = self.clock()
        for cid, command in list(self.commands.items()):
            if command["status"] == "pending" and now - command["started"] >= 12:
                self.finish(cid, {"success": False, "reason": "relay_timeout", "outcome_unknown": True})
        for rid, (_, _, finished) in list(self.completed.items()):
            if now - finished >= 60:
                del self.completed[rid]

    def on_reading(self, data):
        """Internal validated ingest; adapters use ingest_environment for serialization."""
        now = self.clock()
        sid, seq, age = data.get("sample_id"), data.get("seq"), data.get("age_ms")
        if not isinstance(sid, str) or not re.fullmatch(r"[0-9a-fA-F]{8}-[0-9]+", sid):
            return False
        boot, suffix = sid.split("-")
        if type(seq) is not int or not 0 <= seq < 2**32 or str(seq) != suffix:
            return False
        if boot != self.boot:
            if boot in self.boots:
                return False
            self.boots.append(boot)
            self.boots = self.boots[-64:]
            self.boot, self.sequence = boot, -1
        if seq <= self.sequence:
            return False
        self.sequence = seq
        self.last_seen["sensor"] = now
        self.sensor = dict(data)
        if (data.get("sensor_ok") is not True or not number(age) or not 0 <= age <= 6000 or
            not number(data.get("temperature")) or not -40 <= data["temperature"] <= 125 or
            not number(data.get("humidity")) or not 0 <= data["humidity"] <= 100):
            self.fan.temperature_at = None
            self.fan.timers.clear()
            self.sensor["sensor_ok"] = False
            self.sensor.pop("temperature", None)
            self.sensor.pop("humidity", None)
            return True
        self.fan.temperature_reading(data["temperature"], now-age/1000, now)
        old = self.environment_alarm
        if data["temperature"] > 32 or data["humidity"] > 80:
            self.environment_alarm = True
        elif data["temperature"] < 30 and data["humidity"] < 75:
            self.environment_alarm = False
        current = self.environment_alarm
        if old != current:
            self.event("environment_alarm" if current else "environment_cleared",
                       {**data, "armed": self.armed}, snapshot=current)
        self.send_wanted()
        return True

    def on_vision(self, data, captured_at=None, jpeg=None):
        with self.lock:
            now = self.clock()
            captured_at = now if captured_at is None else captured_at
            count = data.get("people_count")
            if type(count) is not int or count < 0 or not 0 <= now - captured_at <= 3:
                self.vision_failed("invalid_or_old_result")
                return
            if self.vision_at is not None and captured_at <= self.vision_at:
                return
            self.vision_at, self.vision_count, self.vision_error = captured_at, count, None
            self.last_seen["vision"] = now
            if jpeg:
                self.jpeg, self.jpeg_at = jpeg, captured_at
            # Ignore a result that arrived after its completed window was already closed.
            if int(captured_at) > self.last_closed_bin:
                self.bins[int(captured_at)] = (count, captured_at)
            if count == 0:
                self.presence_since, self.presence_triggered = None, False
            elif self.armed:
                self.presence_since = captured_at if self.presence_since is None else self.presence_since
                if captured_at - self.presence_since > 2 and not self.presence_triggered:
                    self.presence_triggered, self.intrusion = True, True
                    self.alarm_target = True
                    self.retry.pop(4, None)
                    self.event("intrusion", {"people_count": count, "armed": True}, snapshot=True)
                    self.report_mode()
                    self.send_wanted()
            self.send_cloud("vision_ai", {"people_count": count, "armed": self.armed,
                                         "intrusion": self.intrusion, "camera_ok": True})

    def vision_failed(self, reason):
        if self.vision_error != reason:
            self.event("camera_unavailable", {"reason": reason})
            self.send_cloud("vision_ai", {"camera_ok": False, "armed": self.armed,
                                         "intrusion": self.intrusion})
        self.vision_error = reason
        self.vision_at = None
        self.presence_since = None
        self.bins.clear()
        self.fan.camera_lost()

    def observe_relay(self, data):
        was_ready = self.relay_ready()
        lease = data.get("lease")
        if not isinstance(lease, str) or not 0 < len(lease) < 24:
            return
        old_relay = self.relay
        self.relay_lease, self.relay_seen_at = lease, self.clock()
        self.last_seen["relay"] = self.relay_seen_at
        self.relay = dict(data)
        if not was_ready:
            self.retry.clear()
            if data.get("ch1") is True:
                self.fan.on_at = self.clock()
            self.event("relay_connected", {"control_initialized": self.fan.demand is not None})
        for channel in range(1, 5):
            if old_relay.get(f"ch{channel}_locked") is True and data.get(f"ch{channel}_locked") is False:
                last, _, context = self.retry.get(channel, (-100, 0, None))
                self.retry[channel] = (last, 0, context)
            cid = data.get(f"ch{channel}_command_id")
            if not isinstance(cid, str) or not 0 < len(cid) < 64 or cid == self.metadata.get(channel):
                continue
            self.metadata[channel] = cid
            source = data.get(f"ch{channel}_source")
            command = self.commands.get(cid)
            if (command and command["method"] == "setRelay" and command["params"]["channel"] == channel
                    and data.get(f"ch{channel}") is command["params"]["state"]):
                if command["status"] == "pending":
                    observed = {f"ch{n}": data[f"ch{n}"] for n in range(1, 5) if type(data.get(f"ch{n}")) is bool}
                    self.finish(cid, {"success": True, "reason": "applied_observed", "command_id": cid,
                                      "confirmed_by": "relay_telemetry", **observed})
                elif channel == 1 and source == "gateway_auto" and data.get("ch1") is True and self.fan.on_at is None:
                    # An ACK may have timed out; metadata still confirms that this
                    # exact intention was applied. Start a conservative ON minimum.
                    self.fan.acknowledged_on(self.clock())
            if source != "gateway_auto":
                self.manual_applied(channel, cid, source)

    def send_wanted(self):
        now = self.clock()
        if not self.relay_ready():
            return
        targets = {4: self.alarm_target}
        if self.fan.can_send(now, self.relay.get("ch1_locked", False)):
            targets[1] = self.fan.target
        for channel, state in targets.items():
            if state is None:
                continue
            # An ON cycle needs its first acknowledgement even when already physically ON.
            needs_on_ack = channel == 1 and state and self.fan.on_at is None
            if self.relay.get(f"ch{channel}") is state and not needs_on_ack:
                continue
            if not state and self.relay.get(f"ch{channel}_locked") is True:
                continue
            context = (state, self.relay.get(f"ch{channel}_locked"), self.relay.get(f"ch{channel}_reason"))
            last, attempts, previous = self.retry.get(channel, (-100, 0, context))
            if context != previous:
                attempts = 0
            if now-last < 5 or attempts >= 3:
                continue
            result = self.submit("setRelay", {"channel": channel, "state": state}, "gateway_auto")
            if result.get("accepted"):
                self.retry[channel] = (now, attempts+1, context)

    def tick(self):
        with self.lock:
            now = self.clock()
            if self.arm_at is not None and now >= self.arm_at:
                self.armed, self.arm_at = True, None
                self.presence_since, self.presence_triggered = None, False
                self.event("armed", {})
                self.report_mode()
            if self.vision_at is not None and now-self.vision_at > 3:
                self.vision_failed("stale")
            # Never fill a missing bin using a previous camera result.
            end = int(now)-1
            if end-self.last_closed_bin > 120:
                self.fan.camera_lost()
                self.last_closed_bin = end-1
            while self.last_closed_bin < end:
                self.last_closed_bin += 1
                entry = self.bins.pop(self.last_closed_bin, None)
                self.fan.people_bin(entry[0] if entry else None,
                                    entry[1] if entry else float(self.last_closed_bin), now)
            self.fan.evaluate(now)
            self.expire_pending()
            self.send_wanted()

    def handle_rpc(self, device, rid, method, params):
        """Execute a decoded remote intention with bounded application deduplication."""
        with self.lock:
            if type(rid) is not int or not 0 <= rid <= 2147483647:
                return
            if device == "vision_ai":
                fingerprint = json.dumps({"method": method, "params": params}, sort_keys=True)
                self.mode_results = {key: value for key, value in self.mode_results.items() if self.clock()-value[2] < 60}
                if rid in self.mode_results:
                    old, result, _ = self.mode_results[rid]
                    self.bus.reply_rpc({"device": device, "id": rid, "data": result if old == fingerprint else
                                                  {"success": False, "reason": "rpc_id_conflict"}})
                    return
                if method == "setArmed" and isinstance(params, dict) and type(params.get("armed")) is bool:
                    self.set_armed(params["armed"])
                    result = {"success": True}
                elif method == "ackAlarm" and isinstance(params, dict):
                    self.clear_intrusion()
                    result = {"success": True}
                else:
                    result = {"success": False, "reason": "invalid_command"}
                self.mode_results[rid] = (fingerprint, result, self.clock())
                while len(self.mode_results) > 128:
                    del self.mode_results[next(iter(self.mode_results))]
                self.bus.reply_rpc({"device": device, "id": rid, "data": result})
                return
            if device != "relay_controller":
                self.bus.reply_rpc({"device": device, "id": rid, "data": {"success": False, "reason": "unknown_device"}})
                return
            self.expire_pending()
            fingerprint = json.dumps({"method": method, "params": params}, sort_keys=True)
            if rid in self.completed:
                old, result, _ = self.completed[rid]
                self.bus.reply_rpc({"device": device, "id": rid, "data": result if old == fingerprint else
                                              {"success": False, "reason": "rpc_id_conflict"}})
                return
            if rid in self.waiting:
                if self.waiting[rid][2] != fingerprint:
                    self.bus.reply_rpc({"device": device, "id": rid,
                                                  "data": {"success": False, "reason": "rpc_id_conflict"}})
                return
            result = self.submit(method, params, "coreiot", rpc=(rid, fingerprint))
            if not result.get("accepted"):
                self.bus.reply_rpc({"device": device, "id": rid, "data": result})

    def state(self):
        with self.lock:
            now = self.clock()
            return {"connections": {"local_mqtt": self.local_connected, "coreiot": self.cloud_connected},
                    "sensor": {**self.sensor, "fresh": self.fan.fresh_temperature(now)},
                    "relay": {**{k: v for k, v in self.relay.items() if k != "lease"}, "fresh": self.relay_ready()},
                    "vision": {"people_count": self.vision_count, "fresh": self.vision_at is not None and now-self.vision_at <= 3,
                               "frame_fresh": self.jpeg_at is not None and now-self.jpeg_at <= 3,
                               "error": self.vision_error},
                    "security": {"armed": self.armed, "arming_seconds": max(0, self.arm_at-now) if self.arm_at is not None else 0,
                                 "intrusion": self.intrusion},
                    "fan": {**self.fan.context(), "manual_hold": self.fan.manual_hold, "target": self.fan.target,
                            "baseline_samples": len(self.fan.history), "on_seconds": now-self.fan.on_at if self.fan.on_at is not None else None,
                            "retry_exhausted": self.retry.get(1, (0, 0, None))[1] >= 3},
                    "environment_alarm": self.environment_alarm,
                    "last_seen_s_ago": {k: max(0, now-self.last_seen[k]) if k in self.last_seen else None
                                        for k in ("sensor", "relay", "vision")}}
