"""Deterministic comfort controller. All timestamps are laptop monotonic seconds."""
from collections import deque
from statistics import median
import math


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


class FanPolicy:
    def __init__(self, emit=lambda kind, data: None):
        self.emit = emit
        self.hot = None
        self.crowd = False
        self.temperature = None
        self.temperature_at = None
        self.camera_at = None
        self.people = None
        self.history = deque(maxlen=30)
        self.smoothing = deque(maxlen=3)
        self.baseline = None
        self.last_bin = None
        self.timers = {}
        self.demand = None
        self.manual_hold = False
        self.target = None
        self.on_at = None

    def context(self):
        return dict(temperature=self.temperature, people_count=self.people,
                    baseline=self.baseline, H=self.hot, C=self.crowd, F=self.demand)

    def fresh_temperature(self, now):
        return self.temperature_at is not None and 0 <= now - self.temperature_at <= 6

    def fresh_camera(self, now):
        return self.camera_at is not None and 0 <= now - self.camera_at <= 3

    def temperature_reading(self, value, sampled_at, now):
        self.temperature, self.temperature_at = value, sampled_at
        previous = self.hot
        if value > 30:
            self.hot = True
        elif value < 28:
            self.hot = False
        if previous != self.hot:
            self.emit("heat_changed", self.context())
        # A false condition between camera bins also breaks continuity.
        if value <= 28:
            self.timers.pop("confirm", None)
        if value >= 27:
            self.timers.pop("cool", None)
        self.evaluate(now)

    def camera_lost(self):
        self.timers.clear()
        self.history.clear()
        self.smoothing.clear()
        self.people = None
        self.camera_at = None
        if not self.crowd:
            self.baseline = None

    def held(self, name, condition, now):
        if not condition:
            self.timers.pop(name, None)
            return False
        self.timers.setdefault(name, now)
        return now - self.timers[name] >= 60

    def people_bin(self, count, sampled_at, now):
        """One NEW result per completed second; None denotes a missing window."""
        second = int(sampled_at)
        if self.last_bin is not None and second <= self.last_bin:
            return
        if self.last_bin is not None and second != self.last_bin + 1:
            self.camera_lost()
        self.last_bin = second
        if count is None or now - sampled_at > 3:
            self.camera_lost()
            self.evaluate(now)
            return
        self.camera_at = sampled_at
        self.smoothing.append(count)
        if len(self.smoothing) < 3:
            return
        self.people = median(self.smoothing)
        if self.baseline is None and len(self.history) == 30:
            base = median(self.history)
            if self.people >= base + 3:
                self.baseline = base
                self.emit("surge_started", self.context())
        if self.baseline is not None:
            low = self.people <= self.baseline + 1
            ended = self.held("low", low, sampled_at)
            if self.fresh_temperature(now):
                if self.crowd:
                    cool = self.held("cool", self.temperature < 27, sampled_at)
                    if ended or cool:
                        self.crowd = False
                        self.emit("crowd_changed", self.context())
                elif self.held("confirm", self.people >= self.baseline + 3 and
                               self.temperature > 28, sampled_at):
                    self.crowd = True
                    self.emit("crowd_changed", self.context())
            else:
                self.timers.clear()
                ended = False  # freeze C while temperature is unknown
            if ended:
                self.emit("surge_ended", self.context())
                self.baseline = None
                self.history.clear()
                self.timers.clear()
        if self.baseline is None:
            self.history.append(self.people)
        self.evaluate(now)

    def evaluate(self, now):
        if not self.fresh_temperature(now):
            self.timers.clear()
            return
        if not self.fresh_camera(now):
            self.camera_lost()
        demand = True if self.hot is True or self.crowd else (
            False if self.hot is False and self.fresh_camera(now) and
            (self.baseline is not None or len(self.history) == 30) else None)
        if demand is not None and demand != self.demand:
            self.demand = demand
            self.manual_hold = False
            self.target = demand
            if demand:
                self.on_at = None
            self.emit("fan_demand_changed", self.context())

    def manual(self):
        self.manual_hold = True
        self.target = None
        self.on_at = None

    def acknowledged_on(self, now):
        self.on_at = now

    def can_send(self, now, locked=False):
        if self.manual_hold or self.target is None:
            return False
        if self.target:
            return self.fresh_temperature(now) and (self.hot is True or self.crowd)
        return (not locked and self.demand is False and self.fresh_temperature(now)
                and self.fresh_camera(now) and self.on_at is not None and now - self.on_at >= 120)
