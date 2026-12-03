"""L3 risk engine: RULES decide the risk level and the action. The language model
(Phase 2) is only allowed to phrase this decision, never to change it.

Thresholds are configurable and are a first pass modelled on how IMD fishermen
warnings and INCOIS high-wave / ocean-state alerts are framed (wind speed, wave
height, cyclone stage). They must be checked against the official IMD and INCOIS
operating procedures before any real use.

Safety asymmetry: when data is stale or two sources disagree, choose the SAFER action.
"""
from dataclasses import dataclass, field

LEVELS = ["green", "yellow", "orange", "red"]
WIND = [(28, 0), (45, 1), (60, 2), (999, 3)]       # sustained km/h -> level
WAVE = [(1.5, 0), (2.5, 1), (3.5, 2), (99, 3)]     # significant wave height m -> level
ACTIONS = {
    "red": "return_now",        # at sea: return to the nearest harbour now; ashore: do not go
    "orange": "do_not_venture",  # do not go out; if at sea, move towards the coast
    "yellow": "caution",         # go only with care, stay near the coast, keep listening
    "green": "normal",
}
STALE_H = 12                     # older than this and no valid message -> treat as unknown


@dataclass
class Decision:
    level: str
    action: str
    reasons: list = field(default_factory=list)       # (code, fact_ids)
    confidence: str = "high"                           # high / medium / low
    conflict: bool = False
    stale: bool = False
    pfz: list = field(default_factory=list)            # msg ids of usable fishing zones


def _lvl(x, table):
    for thr, lv in table:
        if x < thr:
            return lv
    return 3


def decide(state):
    act = state.active()
    lvl, reasons = 0, []
    probs = []
    for a in act:
        m = f"m{a.msg_id}"
        if a.type == "all_clear":
            continue
        if a.type == "pfz":
            continue
        if a.type in ("cyclone", "tsunami"):
            lv = 3 if a.severity >= 2 else 2
            reasons.append((a.type, [f"{m}.type", f"{m}.sev"]))
        else:
            lv = a.severity
            if a.wind_kmh != 255:
                lw = _lvl(a.wind_kmh, WIND); lv = max(lv, lw)
                if lw >= 1: reasons.append(("wind", [f"{m}.wind"]))
            if a.wave_m is not None:
                lw = _lvl(a.wave_m, WAVE); lv = max(lv, lw)
                if lw >= 1: reasons.append(("wave", [f"{m}.wave"]))
        if lv > 0:
            probs.append(a.probability)
        lvl = max(lvl, lv)

    d = Decision(LEVELS[lvl], ACTIONS[LEVELS[lvl]], reasons)
    d.pfz = [a.msg_id for a in act if a.type == "pfz"] if lvl <= 1 else []

    # confidence from forecast probability
    if probs:
        p = max(probs)
        d.confidence = "high" if p >= 80 else ("medium" if p >= 50 else "low")

    # conflicts -> safer action
    if state.conflicts():
        d.conflict = True; d.confidence = "low"
        lvl = max(lvl, 2)
        d.level, d.action = LEVELS[lvl], ACTIONS[LEVELS[lvl]]
        d.reasons.append(("conflict", []))

    # stale: no valid information, or an expired warning with nothing newer
    if state.stale_hours() > STALE_H or (not act and state.expired_warnings()):
        d.stale = True; d.confidence = "low"
        if state.expired_warnings():
            lvl = max(lvl, 2)
            d.level, d.action = LEVELS[lvl], ACTIONS[LEVELS[lvl]]
        d.reasons.append(("stale", []))
        d.pfz = []
    return d
