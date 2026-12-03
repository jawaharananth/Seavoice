"""L1 alert codec: compact binary messages for one-way satellite broadcast.

INCOIS GEMINI (GAGAN satellite) carries short messages to fishers beyond mobile range,
but its exact message format is not public. This codec is MODELLED on that use case
(short, fixed-size, checksummed, versioned) and is meant to be swapped for the real
format once available.

Layout (big-endian, 23 bytes + 2 byte CRC = 25 bytes):
  B  version
  B  alert type        (see TYPES)
  B  severity          0 none, 1 watch, 2 alert, 3 warning
  I  issued            minutes since 2020-01-01 00:00 UTC
  B  valid_hours
  h h h h  area bbox   lat_min, lon_min, lat_max, lon_max in 0.01 degree
  B  wind_kmh          sustained (255 = n/a)
  B  gust_kmh          (255 = n/a)
  B  wave_dm           significant wave height in decimetres (255 = n/a)
  B  direction         0-7 = N, NE, E, SE, S, SW, W, NW of the hazard / fishing zone; 255 = n/a
  B  probability       0-100 %
  H  msg_id
  H  CRC-16/CCITT over all previous bytes
For PFZ (potential fishing zone) messages: the bbox is the zone, wind is reused as
depth in units of 10 m, and gust as distance from the shore landing centre in km.
"""
import struct, base64
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta, timezone

VERSION = 1
EPOCH = datetime(2020, 1, 1, tzinfo=timezone.utc)
TYPES = {1: "cyclone", 2: "high_wave", 3: "pfz", 4: "squall", 5: "tsunami", 6: "all_clear"}
TYPE_ID = {v: k for k, v in TYPES.items()}
DIRS = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"]
NA = 255
_FMT = ">BBBIBhhhhBBBBBHH"


def crc16(data: bytes) -> int:
    crc = 0xFFFF
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


@dataclass
class Alert:
    type: str
    severity: int
    issued: datetime
    valid_hours: int
    lat_min: float
    lon_min: float
    lat_max: float
    lon_max: float
    wind_kmh: int = NA
    gust_kmh: int = NA
    wave_m: float = None
    direction: str = None
    probability: int = 100
    msg_id: int = 0

    @property
    def valid_until(self):
        return self.issued + timedelta(hours=self.valid_hours)

    def covers(self, lat, lon):
        return self.lat_min <= lat <= self.lat_max and self.lon_min <= lon <= self.lon_max

    def to_dict(self):
        d = asdict(self); d["issued"] = self.issued.isoformat(); return d


def encode(a: Alert) -> bytes:
    mins = int((a.issued - EPOCH).total_seconds() // 60)
    wave = NA if a.wave_m is None else min(254, int(round(a.wave_m * 10)))
    dirn = NA if a.direction is None else DIRS.index(a.direction)
    body = struct.pack(_FMT[:-1], VERSION, TYPE_ID[a.type], a.severity, mins, a.valid_hours,
                       round(a.lat_min * 100), round(a.lon_min * 100),
                       round(a.lat_max * 100), round(a.lon_max * 100),
                       min(a.wind_kmh, NA), min(a.gust_kmh, NA), wave, dirn, a.probability, a.msg_id)
    return body + struct.pack(">H", crc16(body))


class CodecError(ValueError):
    pass


def decode(b: bytes) -> Alert:
    if len(b) != struct.calcsize(_FMT):
        raise CodecError(f"bad length {len(b)}")
    if crc16(b[:-2]) != struct.unpack(">H", b[-2:])[0]:
        raise CodecError("checksum failed (corrupted message)")
    v, t, sev, mins, vh, a, b_, c, d, w, g, wave, dirn, prob, mid, _ = struct.unpack(_FMT, b)
    if v != VERSION:
        raise CodecError(f"unknown version {v}")
    if t not in TYPES:
        raise CodecError(f"unknown alert type {t}")
    return Alert(TYPES[t], sev, EPOCH + timedelta(minutes=mins), vh, a / 100, b_ / 100, c / 100, d / 100,
                 w, g, None if wave == NA else wave / 10, None if dirn == NA else DIRS[dirn], prob, mid)


def to_text(b: bytes) -> str:
    """printable form for SMS / logs (40 characters)."""
    return base64.b32encode(b).decode().rstrip("=")


def from_text(s: str) -> bytes:
    return base64.b32decode(s + "=" * (-len(s) % 8))
