"""L2 sea-state graph: the typed facts the phone currently believes, for THIS boat.

Each fact keeps its value, unit, source message, issue time and validity. The graph
answers: which alerts cover my position, which are stale, and do any disagree.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import math
from codec import Alert

SEVERITY_RANK = {0: 0, 1: 1, 2: 2, 3: 3}


@dataclass
class Fact:
    fid: str
    kind: str
    value: object
    unit: str
    msg_id: int
    issued: datetime
    valid_until: datetime


@dataclass
class SeaState:
    lat: float
    lon: float
    now: datetime
    alerts: list = field(default_factory=list)

    def add(self, a: Alert):
        self.alerts.append(a)

    # --- which alerts matter for this boat right now ---
    def relevant(self):
        cov = [a for a in self.alerts if a.covers(self.lat, self.lon) or a.type in ("pfz", "cyclone")]
        return sorted(cov, key=lambda a: a.issued)

    def active(self):
        return [a for a in self.relevant() if a.valid_until >= self.now]

    def stale_hours(self):
        """hours since the newest message for this boat; inf if none."""
        r = self.relevant()
        return math.inf if not r else (self.now - max(a.issued for a in r)).total_seconds() / 3600

    def expired_warnings(self):
        return [a for a in self.relevant() if a.valid_until < self.now and a.severity >= 2 and a.type != "pfz"]

    def conflicts(self):
        """same hazard type, overlapping validity, severities 2+ levels apart, or an
        all-clear issued while a warning is still valid."""
        act = [a for a in self.active() if a.type != "pfz"]
        out = []
        for i, a in enumerate(act):
            for b in act[i + 1:]:
                if a.type == b.type and abs(a.severity - b.severity) >= 2:
                    out.append((a.msg_id, b.msg_id, "severity mismatch"))
                kinds = {a.type, b.type}
                if "all_clear" in kinds and kinds - {"all_clear"}:
                    w = a if a.type != "all_clear" else b
                    if w.severity >= 2:
                        out.append((a.msg_id, b.msg_id, "all-clear while warning valid"))
        return out

    def facts(self):
        """flatten active alerts into facts with ids, for the verifier and the renderer."""
        F = []
        for a in self.active():
            base = f"m{a.msg_id}"
            F.append(Fact(f"{base}.type", "type", a.type, "", a.msg_id, a.issued, a.valid_until))
            F.append(Fact(f"{base}.sev", "severity", a.severity, "", a.msg_id, a.issued, a.valid_until))
            if a.type == "pfz":
                F.append(Fact(f"{base}.depth", "depth_m", a.wind_kmh * 10, "m", a.msg_id, a.issued, a.valid_until))
                F.append(Fact(f"{base}.dist", "distance_km", a.gust_kmh, "km", a.msg_id, a.issued, a.valid_until))
            else:
                if a.wind_kmh != 255:
                    F.append(Fact(f"{base}.wind", "wind_kmh", a.wind_kmh, "km/h", a.msg_id, a.issued, a.valid_until))
                if a.gust_kmh != 255:
                    F.append(Fact(f"{base}.gust", "gust_kmh", a.gust_kmh, "km/h", a.msg_id, a.issued, a.valid_until))
                if a.wave_m is not None:
                    F.append(Fact(f"{base}.wave", "wave_m", a.wave_m, "m", a.msg_id, a.issued, a.valid_until))
            if a.direction:
                F.append(Fact(f"{base}.dir", "direction", a.direction, "", a.msg_id, a.issued, a.valid_until))
            F.append(Fact(f"{base}.prob", "probability", a.probability, "%", a.msg_id, a.issued, a.valid_until))
            F.append(Fact(f"{base}.valid", "valid_hours_left",
                          max(0, round((a.valid_until - self.now).total_seconds() / 3600)), "h",
                          a.msg_id, a.issued, a.valid_until))
        return F
