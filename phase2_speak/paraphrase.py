"""Training targets with variety, in two forms:
  slot form   "Wind will blow at {WIND} km per hour ... {GUIDE:G05}"
  plain form  the same sentence with the real values and guideline text filled in

Design rule: connecting words vary, but the SAFETY LEXICON is fixed: action phrases,
alarm headers and confidence phrases always contain the exact key phrases the Phase 1
verifier checks. The model may say things in different ways, but never change what
the warning means.
"""
import random, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "phase1_signal"))
from render import DIR_TA, DIR_EN, _pick, _fmt          # noqa: E402
import guides                                             # noqa: E402

V = {
 "ta": {
  "head.red": ["அபாயம்!"], "head.orange": ["எச்சரிக்கை!"], "head.yellow": ["கவனம்."],
  "cyclone": ["புயல் எச்சரிக்கை உள்ளது, உங்களுக்கு {DIR} திசையில்.", "உங்களுக்கு {DIR} திசையில் புயல் உள்ளது.",
              "{DIR} திசையில் புயல் எச்சரிக்கை விடுக்கப்பட்டுள்ளது."],
  "cyclone_nodir": ["புயல் எச்சரிக்கை உள்ளது.", "புயல் எச்சரிக்கை விடுக்கப்பட்டுள்ளது."],
  "wind": ["காற்று மணிக்கு {WIND} கி.மீ. வேகத்தில் வீசும்.", "மணிக்கு {WIND} கி.மீ. வேகத்தில் காற்று வீசும்.",
           "காற்றின் வேகம் மணிக்கு {WIND} கி.மீ. இருக்கும்."],
  "wind_gust": ["காற்று மணிக்கு {WIND} கி.மீ. வேகத்தில் வீசும், சில நேரம் {GUST} கி.மீ. வரை.",
                "மணிக்கு {WIND} கி.மீ. வேகத்தில் காற்று வீசும்; இடையிடையே {GUST} கி.மீ. வரை அதிகரிக்கும்.",
                "காற்றின் வேகம் மணிக்கு {WIND} கி.மீ., சில சமயம் {GUST} கி.மீ. வரை."],
  "wave": ["அலை உயரம் {WAVE} மீட்டர் வரை இருக்கும்.", "அலைகள் {WAVE} மீட்டர் உயரம் வரை எழும்.",
           "கடலில் {WAVE} மீட்டர் உயர அலைகள் இருக்கும்."],
  "act.return_now": ["உடனே அருகிலுள்ள துறைமுகத்துக்குத் திரும்புங்கள்.", "தாமதிக்காமல் கரைக்குத் திரும்புங்கள்.",
                     "இப்போதே அருகிலுள்ள கரைக்குத் திரும்புங்கள்."],
  "act.do_not_venture": ["கடலுக்குச் செல்ல வேண்டாம். கடலில் இருந்தால் கரையை நோக்கி வாருங்கள்.",
                         "கடலுக்குச் செல்ல வேண்டாம். ஏற்கனவே கடலில் இருந்தால் கரை பக்கம் நகருங்கள்."],
  "act.caution": ["கவனமாக இருங்கள். கரைக்கு அருகிலேயே இருங்கள், தொடர்ந்து தகவலைக் கேளுங்கள்.",
                  "கவனமாக இருங்கள்; கரையிலிருந்து அதிக தூரம் போக வேண்டாம்."],
  "act.normal": ["கடல் நிலை இயல்பாக உள்ளது.", "கடல் அமைதியாக, இயல்பாக உள்ளது."],
  "conf.high": ["இந்தத் தகவல் உறுதியானது."], "conf.medium": ["இது நடக்க வாய்ப்பு அதிகம்."],
  "conf.low": ["இதை உறுதியாகச் சொல்ல முடியவில்லை."],
  "valid": ["இந்த எச்சரிக்கை இன்னும் {HOURS} மணி நேரம் அமலில் இருக்கும்.",
            "அடுத்த {HOURS} மணி நேரத்துக்கு இந்த எச்சரிக்கை பொருந்தும்."],
  "conflict": ["இரண்டு செய்திகள் ஒன்றுக்கொன்று முரண்படுகின்றன. பாதுகாப்புக்காகவே இந்த அறிவுரை.",
               "வந்த செய்திகள் ஒன்றுக்கொன்று ஒத்துப்போகவில்லை, அதனால் பாதுகாப்பான அறிவுரை தரப்படுகிறது."],
  "stale": ["புதிய தகவல் இல்லை. பாதுகாப்புக்காகவே இந்த அறிவுரை.",
            "சமீபத்திய தகவல் கிடைக்கவில்லை, அதனால் பாதுகாப்பான அறிவுரை தரப்படுகிறது."],
  "pfz": ["மீன் கிடைக்க வாய்ப்புள்ள பகுதி: கரையிலிருந்து {DIST} கி.மீ., {DIR} திசையில், ஆழம் சுமார் {DEPTH} மீட்டர்.",
          "கரையிலிருந்து {DIR} திசையில் {DIST} கி.மீ. தூரத்தில், சுமார் {DEPTH} மீட்டர் ஆழத்தில் மீன் கிடைக்கும் பகுதி உள்ளது."],
 },
 "en": {
  "head.red": ["Danger!"], "head.orange": ["Warning!"], "head.yellow": ["Caution."],
  "cyclone": ["There is a cyclone warning, to your {DIR}.", "A cyclone warning is in force to your {DIR}.",
              "There is a cyclone to your {DIR}."],
  "cyclone_nodir": ["There is a cyclone warning.", "A cyclone warning is in force."],
  "wind": ["Wind will blow at {WIND} km per hour.", "Expect winds of {WIND} km per hour.",
           "The wind speed will be {WIND} km per hour."],
  "wind_gust": ["Wind will blow at {WIND} km per hour, gusting to {GUST}.",
                "Expect winds of {WIND} km per hour, with gusting to {GUST} km per hour.",
                "The wind will be {WIND} km per hour, at times gusting to {GUST}."],
  "wave": ["Waves will be up to {WAVE} metres high.", "Expect waves of up to {WAVE} metres.",
           "Wave height will reach {WAVE} metres."],
  "act.return_now": ["Return to the nearest harbour now.", "Return now to the closest harbour.",
                     "Return to the shore without delay."],
  "act.do_not_venture": ["Do not go to sea. If you are at sea, move towards the coast.",
                         "Do not go out to sea. If you are already out, head towards the coast."],
  "act.caution": ["Be careful. Stay close to the coast and keep listening for updates.",
                  "Be careful and keep within easy reach of the coast."],
  "act.normal": ["The sea is normal.", "Sea conditions are normal."],
  "conf.high": ["This information is certain."], "conf.medium": ["This is likely to happen."],
  "conf.low": ["This cannot be said with certainty."],
  "valid": ["This warning holds for {HOURS} more hours.", "The warning stays in force for {HOURS} more hours."],
  "conflict": ["Two messages disagree. This advice is given for safety.",
               "The messages received do not agree, so the safer advice is given."],
  "stale": ["There is no fresh information. This advice is given for safety.",
            "No recent update has arrived, so the safer advice is given."],
  "pfz": ["Likely fishing zone: {DIST} km from the shore, to the {DIR}, depth about {DEPTH} metres.",
          "Fish are likely {DIST} km from the shore to the {DIR}, at about {DEPTH} metres depth."],
 },
}


def slot_values(decision, state):
    """the facts each slot may take, plus proofs."""
    facts = state.facts(); S = {}
    codes = {c for c, _ in decision.reasons}
    w, g, wv = _pick(facts, "wind_kmh"), _pick(facts, "gust_kmh"), _pick(facts, "wave_m")
    if "cyclone" in codes:
        a = next(a for a in state.active() if a.type == "cyclone")
        d = next((f for f in facts if f.fid == f"m{a.msg_id}.dir"), None)
        if d: S["DIR"] = d
    if w and ("wind" in codes or "cyclone" in codes):
        S["WIND"] = w
        if g and g.msg_id == w.msg_id: S["GUST"] = g
    if wv and ("wave" in codes or "cyclone" in codes):
        S["WAVE"] = wv
    if decision.level in ("orange", "red") and not decision.stale:
        v = [f for f in facts if f.kind == "valid_hours_left" and
             any(f.msg_id == int(fid.split(".")[0][1:]) for _, ids in decision.reasons for fid in ids)]
        if v: S["HOURS"] = max(v, key=lambda f: f.value)
    for i, mid in enumerate(decision.pfz[:2], 1):
        F = {f.kind: f for f in facts if f.msg_id == mid}
        if "direction" in F:
            S[f"DIST_{i}"], S[f"DIR_{i}"], S[f"DEPTH_{i}"] = F["distance_km"], F["direction"], F["depth_m"]
    return S


def build(decision, state, lang, rng):
    """returns (slot_text, plain_text, slots{name: display value}, guide_ids)"""
    S = slot_values(decision, state); v = V[lang]; parts = []
    codes = {c for c, _ in decision.reasons}
    pick = lambda k: rng.choice(v[k])
    if f"head.{decision.level}" in v: parts.append(pick(f"head.{decision.level}"))
    if "cyclone" in codes: parts.append(pick("cyclone") if "DIR" in S else pick("cyclone_nodir"))
    if "WIND" in S: parts.append(pick("wind_gust") if "GUST" in S else pick("wind"))
    if "WAVE" in S: parts.append(pick("wave"))
    parts.append(pick(f"act.{decision.action}"))
    gids = guides.retrieve(decision)
    tail = []
    if decision.conflict: tail.append(pick("conflict"))
    if decision.stale: tail.append(pick("stale"))
    if decision.level != "green" or decision.stale: tail.append(pick(f"conf.{decision.confidence}"))
    if "HOURS" in S: tail.append(pick("valid"))
    if len(tail) > 1 and rng.random() < 0.3:            # mild order variation in the tail
        tail[-1], tail[-2] = tail[-2], tail[-1]
    parts += tail
    for i in (1, 2):
        if f"DIST_{i}" in S:
            parts.append(pick("pfz").replace("{DIST}", f"{{DIST_{i}}}").replace("{DIR}", f"{{DIR_{i}}}")
                         .replace("{DEPTH}", f"{{DEPTH_{i}}}"))
    if gids:
        parts.append(f"{{GUIDE:{gids[0]}}}")
    slot_text = " ".join(parts)
    D = DIR_TA if lang == "ta" else DIR_EN
    disp = {k: (D[f.value] if k.startswith("DIR") else _fmt(f.value)) for k, f in S.items()}
    return slot_text, fill(slot_text, disp, lang), disp, gids


def fill(slot_text, disp, lang):
    """replace slots by values; unknown slots stay visible (the verifier will reject them)."""
    import re
    def rep(m):
        name = m.group(1)
        if name.startswith("GUIDE:"):
            gid = name.split(":", 1)[1]
            return guides.text(gid, lang) if gid in guides.GUIDES else m.group(0)
        return disp.get(name, m.group(0))
    return re.sub(r"\{([A-Z_0-9]+(?::G\d\d)?)\}", rep, slot_text)
