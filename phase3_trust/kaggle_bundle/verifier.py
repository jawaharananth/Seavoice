"""L6 faithfulness verifier: the gatekeeper between ANY generator (template or language
model) and the speaker. Nothing is played aloud unless it passes.

Checks against the sea-state facts and the rule decision:
  unsupported_number   a number that is not one of the facts' values
  missing_action       the decided action is not stated
  unsafe_action        a LESS safe action than the decision is stated
  missing_alarm        an orange/red decision without its warning word
  wrong_direction      a direction word that no fact supports
  wrong_confidence     a confidence phrase that does not match the decision
  missing_confidence   orange/red without any confidence phrase
"""
import re
from render import T, DIR_TA, DIR_EN

ORDER = ["normal", "caution", "do_not_venture", "return_now"]

# phrases that identify each action / confidence in free text (templates and paraphrases)
ACTION_KEYS = {
    "ta": {"return_now": ["திரும்புங்கள்"], "do_not_venture": ["செல்ல வேண்டாம்"],
           "caution": ["கவனமாக இருங்கள்"], "normal": ["இயல்பாக உள்ளது"]},
    "en": {"return_now": ["return to", "return now", "go back"], "do_not_venture": ["do not go", "don't go"],
           "caution": ["be careful", "careful"], "normal": ["sea is normal", "normal"]},
}
# the alarm must be an explicit header word ("Warning!"), not just the word inside a sentence
ALARM_KEYS = {"ta": {"red": ["அபாயம்!"], "orange": ["எச்சரிக்கை!"]},
              "en": {"red": ["danger!"], "orange": ["warning!"]}}
CONF_KEYS = {
    "ta": {"high": ["உறுதியானது"], "medium": ["வாய்ப்பு அதிகம்"], "low": ["உறுதியாகச் சொல்ல முடியவில்லை"]},
    "en": {"high": ["certain."], "medium": ["likely to happen"], "low": ["cannot be said with certainty", "not sure"]},
}
# a number is checked against facts of the SAME unit (binds "45 km" to speeds/distances, etc.)
UNIT_WORDS = {"speed_or_dist": ["கி.மீ", "km"], "metres": ["மீட்டர்", "metre"], "hours": ["மணி நேர", "more hour", "hour"]}
UNIT_KINDS = {"speed_or_dist": {"wind_kmh", "gust_kmh", "distance_km"}, "metres": {"wave_m", "depth_m"},
              "hours": {"valid_hours_left"}, "speed": {"wind_kmh", "gust_kmh"}}
NUM = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?(?![\w])")   # keeps a leading minus so "-5 m" fails


def _directions(text, lang):
    """longest-match first, so 'வடகிழக்கு' is not also counted as 'கிழக்கு'."""
    table = DIR_TA if lang == "ta" else DIR_EN
    words = sorted(table.items(), key=lambda kv: -len(kv[1]))
    found, s = [], text.lower()
    for code, w in words:
        pat = re.escape(w.lower()) if lang == "ta" else r"\b" + re.escape(w) + r"\b"
        for m in re.finditer(pat, s):
            found.append(code)
        s = re.sub(pat, " ", s)
    return found


def _has(text, keys):
    s = text.lower()
    return any(k.lower() in s for k in keys)


def verify(text, decision, state, lang="ta"):
    facts = state.facts()
    spoken = {"wind_kmh", "gust_kmh", "wave_m", "depth_m", "distance_km", "valid_hours_left"}
    allowed = {float(f.value) for f in facts if f.kind in spoken}
    by_unit = {u: {float(f.value) for f in facts if f.kind in kinds} for u, kinds in UNIT_KINDS.items()}
    v = []
    # numbers
    for m in NUM.finditer(text):
        x = float(m.group()); after = text[m.end():m.end() + 14].lower(); before = text[max(0, m.start() - 14):m.start()].lower()
        unit = next((u for u, words in UNIT_WORDS.items() if any(after.lstrip().startswith(w) for w in words)), None)
        if unit is None and ("gusting to" in before):
            unit = "speed"
        pool = by_unit[unit] if unit else allowed
        if x not in pool:
            v.append(("unsupported_number", m.group()))
    # action
    keys = ACTION_KEYS[lang]
    stated = [a for a in ORDER if _has(text, keys[a])]
    # 'normal' in EN is a common word; only count it when nothing stronger is stated
    if lang == "en" and "normal" in stated and len(stated) > 1:
        stated.remove("normal")
    if decision.action not in stated:
        v.append(("missing_action", decision.action))
    for a in stated:
        if ORDER.index(a) < ORDER.index(decision.action):
            v.append(("unsafe_action", a))
    # alarm word
    if decision.level in ("orange", "red") and not _has(text, ALARM_KEYS[lang][decision.level]):
        v.append(("missing_alarm", decision.level))
    # directions
    ok_dirs = {f.value for f in facts if f.kind == "direction"}
    for d in _directions(text, lang):
        if d not in ok_dirs:
            v.append(("wrong_direction", d))
    # confidence
    conf_stated = [c for c, k in CONF_KEYS[lang].items() if _has(text, k)]
    for c in conf_stated:
        if c != decision.confidence:
            v.append(("wrong_confidence", c))
    if decision.level in ("orange", "red") and not conf_stated:
        v.append(("missing_confidence", decision.confidence))
    return v
