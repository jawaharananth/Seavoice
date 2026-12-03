"""Test scenarios for a boat off the Tamil Nadu coast.

Named scenarios include three modelled on recent cyclones that hit the Tamil Nadu
coast. Their numbers are rounded approximations of publicly reported intensity, used
only to create realistic test inputs; they are NOT official IMD bulletins.
  gaja_like      Nov 2018, very severe cyclonic storm, landfall near Vedaranyam
  michaung_like  Dec 2023, severe cyclonic storm, heavy impact on the Chennai coast
  fengal_like    Nov 2024, cyclonic storm, landfall near Puducherry
"""
from datetime import datetime, timedelta, timezone
import random
from codec import Alert, DIRS

BOAT = (10.77, 80.05)                      # ~ off Nagapattinam
NOW = datetime(2026, 11, 30, 6, 0, tzinfo=timezone.utc)
BOX = (9.5, 79.5, 12.0, 81.0)             # alert area covering the boat


def A(type, sev, wind=255, gust=255, wave=None, d=None, prob=100, hours_ago=2, valid=24, mid=1, box=BOX):
    return Alert(type, sev, NOW - timedelta(hours=hours_ago), valid, *box, wind, gust, wave, d, prob, mid)


def named():
    pfz = lambda mid=9: A("pfz", 0, wind=4, gust=25, d="SE", mid=mid)   # depth 40 m, 25 km SE
    return {
        "calm_with_fishing_zone": ([pfz()], "green"),
        "squall_caution": ([A("squall", 1, 35, 45, mid=2), pfz()], "yellow"),
        "high_waves": ([A("high_wave", 2, wave=3.0, mid=3)], "orange"),
        "gaja_like": ([A("cyclone", 3, 100, 120, 5.0, "E", mid=4)], "red"),
        "michaung_like": ([A("cyclone", 3, 90, 110, 4.5, "NE", mid=5)], "red"),
        "fengal_like": ([A("cyclone", 2, 70, 90, 3.5, "N", mid=6)], "red"),
        "conflicting_wave_alerts": ([A("high_wave", 3, wave=3.8, mid=7), A("high_wave", 1, wave=1.8, mid=8)], "red"),
        "all_clear_vs_warning": ([A("cyclone", 3, 90, 110, 4.0, "E", mid=10), A("all_clear", 0, mid=11)], "red"),
        "expired_warning_no_update": ([A("high_wave", 3, wave=3.8, hours_ago=40, valid=24, mid=12)], "orange"),
        "low_probability_squall": ([A("squall", 2, 50, 62, prob=40, mid=13)], "orange"),
    }


def random_scenarios(n, seed=0):
    g = random.Random(seed); out = []
    for i in range(n):
        alerts, mid = [], 1
        for _ in range(g.randint(0, 3)):
            t = g.choice(["cyclone", "high_wave", "squall", "pfz", "pfz", "all_clear"])
            sev = g.randint(0, 3) if t not in ("pfz", "all_clear") else 0
            wind = g.randint(10, 130) if t in ("cyclone", "squall") else (g.randint(1, 9) if t == "pfz" else 255)
            gust = min(254, wind + g.randint(5, 25)) if t in ("cyclone", "squall") else (g.randint(5, 60) if t == "pfz" else 255)
            wave = round(g.uniform(0.5, 6.0), 1) if t in ("cyclone", "high_wave") else None
            d = g.choice(DIRS) if t in ("cyclone", "pfz") or g.random() < 0.3 else None
            alerts.append(A(t, sev, wind, gust, wave, d, g.choice([30, 60, 90, 100]),
                            hours_ago=g.choice([1, 3, 6, 10, 20, 40]), valid=g.choice([6, 12, 24, 48]), mid=mid))
            mid += 1
        out.append(alerts)
    return out
