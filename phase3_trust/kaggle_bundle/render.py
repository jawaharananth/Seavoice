"""Verified templates (Tamil + English) with slot pointers and proofs.

Every sentence is built from a template with named slots like {WIND}; the slot is
filled ONLY from a fact in the sea-state graph, and the sentence carries the ids of
the facts it used (its proof). Phase 2's language model will learn to write fluent
text with the same slots; these templates are the guaranteed-faithful fallback.

Tamil is written in a plain spoken register; numbers stay as digits (as on
fisheries department notices). Native-speaker review is part of the evaluation.
"""
from codec import DIRS

DIR_TA = {"N": "வடக்கு", "NE": "வடகிழக்கு", "E": "கிழக்கு", "SE": "தென்கிழக்கு",
          "S": "தெற்கு", "SW": "தென்மேற்கு", "W": "மேற்கு", "NW": "வடமேற்கு"}
DIR_EN = {"N": "north", "NE": "northeast", "E": "east", "SE": "southeast",
          "S": "south", "SW": "southwest", "W": "west", "NW": "northwest"}

T = {
    "ta": {
        "head.red": "அபாயம்!", "head.orange": "எச்சரிக்கை!", "head.yellow": "கவனம்.", "head.green": "",
        "cyclone": "புயல் எச்சரிக்கை உள்ளது, உங்களுக்கு {DIR} திசையில்.",
        "cyclone_nodir": "புயல் எச்சரிக்கை உள்ளது.",
        "tsunami": "சுனாமி எச்சரிக்கை உள்ளது.",
        "wind": "காற்று மணிக்கு {WIND} கி.மீ. வேகத்தில் வீசும்.",
        "wind_gust": "காற்று மணிக்கு {WIND} கி.மீ. வேகத்தில் வீசும், சில நேரம் {GUST} கி.மீ. வரை.",
        "wave": "அலை உயரம் {WAVE} மீட்டர் வரை இருக்கும்.",
        "act.return_now": "உடனே அருகிலுள்ள துறைமுகத்துக்குத் திரும்புங்கள்.",
        "act.do_not_venture": "கடலுக்குச் செல்ல வேண்டாம். கடலில் இருந்தால் கரையை நோக்கி வாருங்கள்.",
        "act.caution": "கவனமாக இருங்கள். கரைக்கு அருகிலேயே இருங்கள், தொடர்ந்து தகவலைக் கேளுங்கள்.",
        "act.normal": "கடல் நிலை இயல்பாக உள்ளது.",
        "conf.high": "இந்தத் தகவல் உறுதியானது.",
        "conf.medium": "இது நடக்க வாய்ப்பு அதிகம்.",
        "conf.low": "இதை உறுதியாகச் சொல்ல முடியவில்லை.",
        "valid": "இந்த எச்சரிக்கை இன்னும் {HOURS} மணி நேரம் அமலில் இருக்கும்.",
        "conflict": "இரண்டு செய்திகள் ஒன்றுக்கொன்று முரண்படுகின்றன. பாதுகாப்புக்காகவே இந்த அறிவுரை.",
        "stale": "புதிய தகவல் இல்லை. பாதுகாப்புக்காகவே இந்த அறிவுரை.",
        "pfz": "மீன் கிடைக்க வாய்ப்புள்ள பகுதி: கரையிலிருந்து {DIST} கி.மீ., {DIR} திசையில், ஆழம் சுமார் {DEPTH} மீட்டர்.",
    },
    "en": {
        "head.red": "Danger!", "head.orange": "Warning!", "head.yellow": "Caution.", "head.green": "",
        "cyclone": "There is a cyclone warning, to your {DIR}.",
        "cyclone_nodir": "There is a cyclone warning.",
        "tsunami": "There is a tsunami warning.",
        "wind": "Wind will blow at {WIND} km per hour.",
        "wind_gust": "Wind will blow at {WIND} km per hour, gusting to {GUST}.",
        "wave": "Waves will be up to {WAVE} metres high.",
        "act.return_now": "Return to the nearest harbour now.",
        "act.do_not_venture": "Do not go to sea. If you are at sea, move towards the coast.",
        "act.caution": "Be careful. Stay close to the coast and keep listening for updates.",
        "act.normal": "The sea is normal.",
        "conf.high": "This information is certain.",
        "conf.medium": "This is likely to happen.",
        "conf.low": "This cannot be said with certainty.",
        "valid": "This warning holds for {HOURS} more hours.",
        "conflict": "Two messages disagree. This advice is given for safety.",
        "stale": "There is no fresh information. This advice is given for safety.",
        "pfz": "Likely fishing zone: {DIST} km from the shore, to the {DIR}, depth about {DEPTH} metres.",
    },
}


def _fmt(v):
    return f"{v:g}" if isinstance(v, float) else str(v)


def _pick(facts, kind):
    """the most severe value of a kind among active facts (max wind / wave etc.)."""
    c = [f for f in facts if f.kind == kind]
    return max(c, key=lambda f: f.value) if c else None


def render(decision, state, lang="ta"):
    """returns a list of sentences: {key, text, proof:[fact ids], slots:{SLOT: value}}"""
    t, facts, out = T[lang], state.facts(), []
    D = DIR_TA if lang == "ta" else DIR_EN

    def add(key, **slots):
        proof = [f.fid for f in slots.values() if hasattr(f, "fid")]
        vals = {k: (D[v.value] if k == "DIR" else _fmt(v.value)) if hasattr(v, "fid") else _fmt(v)
                for k, v in slots.items()}
        out.append(dict(key=key, text=t[key].format(**vals), proof=proof, slots=vals))

    if t[f"head.{decision.level}"]:
        add(f"head.{decision.level}")
    codes = {c for c, _ in decision.reasons}
    for code in ("cyclone", "tsunami"):
        if code in codes:
            a = next(a for a in state.active() if a.type == code)
            dirf = next((f for f in facts if f.fid == f"m{a.msg_id}.dir"), None)
            if code == "cyclone" and dirf:
                add("cyclone", DIR=dirf)
            else:
                add("cyclone_nodir" if code == "cyclone" else "tsunami")
    w, g, wv = _pick(facts, "wind_kmh"), _pick(facts, "gust_kmh"), _pick(facts, "wave_m")
    if w and ("wind" in codes or "cyclone" in codes):
        if g and g.msg_id == w.msg_id:
            add("wind_gust", WIND=w, GUST=g)
        else:
            add("wind", WIND=w)
    if wv and ("wave" in codes or "cyclone" in codes):
        add("wave", WAVE=wv)
    add(f"act.{decision.action}")
    if decision.conflict:
        add("conflict")
    if decision.stale:
        add("stale")
    if decision.level != "green" or decision.stale:
        add(f"conf.{decision.confidence}")
    if decision.level in ("orange", "red") and not decision.stale:
        v = [f for f in facts if f.kind == "valid_hours_left" and
             any(f.msg_id == int(fid.split(".")[0][1:]) for _, ids in decision.reasons for fid in ids)]
        if v:
            add("valid", HOURS=max(v, key=lambda f: f.value))
    for mid in decision.pfz:
        F = {f.kind: f for f in facts if f.msg_id == mid}
        if "direction" in F:
            add("pfz", DIST=F["distance_km"], DIR=F["direction"], DEPTH=F["depth_m"])
    return out


def to_text(sentences):
    return " ".join(s["text"] for s in sentences)
