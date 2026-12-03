"""Phase 1 evaluation.

1. codec: round trip on 20,000 random alerts; corruption detection with random bit flips
2. risk engine: expected level on named scenarios (incl. cyclone-like, conflict, stale)
3. rendering: Tamil + English messages for named scenarios -> outputs/examples.md
4. verifier: clean messages must pass; seven kinds of simulated language-model errors
   must be caught (5,000 random scenarios x 2 languages)

Usage: python run_phase1.py -> outputs/results.json, outputs/examples.md
"""
import json, random, re
from pathlib import Path
from codec import encode, decode, to_text, CodecError, DIRS
from seastate import SeaState
from risk import decide
from render import render, to_text as join, T, DIR_TA, DIR_EN
from verifier import verify, ACTION_KEYS, ORDER
from scenarios import named, random_scenarios, BOAT, NOW

OUT = Path(__file__).resolve().parent / "outputs"; OUT.mkdir(exist_ok=True)
R = {}


def state_of(alerts):
    s = SeaState(*BOAT, NOW)
    for a in alerts:
        s.add(decode(encode(a)))          # everything goes through the wire format
    return s


# ---------- 1. codec ----------
g = random.Random(0); ok = 0; sizes = set()
scen = random_scenarios(20000, seed=1)
flat = [a for s in scen for a in s]
for a in flat:
    b = encode(a); sizes.add(len(b)); d = decode(b)
    ok += (d.type, d.severity, d.issued, d.valid_hours, d.wind_kmh, d.gust_kmh, d.wave_m, d.direction, d.probability) == \
          (a.type, a.severity, a.issued, a.valid_hours, a.wind_kmh, a.gust_kmh, a.wave_m, a.direction, a.probability)
caught = 0; trials = 20000
for i in range(trials):
    b = bytearray(encode(flat[i % len(flat)]))
    for k in g.sample(range(len(b) * 8), g.randint(1, 3)):     # distinct bits
        b[k // 8] ^= 1 << (k % 8)
    try:
        decode(bytes(b))
    except CodecError:
        caught += 1
R["codec"] = dict(n=len(flat), roundtrip_exact=ok / len(flat), bytes=sorted(sizes),
                  text_chars=len(to_text(encode(flat[0]))), corrupted_detected=caught / trials)
print("codec", R["codec"])

# ---------- 2. risk engine on named scenarios ----------
R["risk_named"] = {}
md = ["# SeaVoice Phase 1: example messages\n",
      "Generated from coded alerts by the rule engine and verified templates. Every sentence carries its proof (fact ids).\n"]
for name, (alerts, expect) in named().items():
    s = state_of(alerts); d = decide(s)
    R["risk_named"][name] = dict(expected=expect, got=d.level, action=d.action, confidence=d.confidence,
                                 conflict=d.conflict, stale=d.stale, ok=d.level == expect)
    md.append(f"\n## {name}\n\nDecision: **{d.level}**, action `{d.action}`, confidence `{d.confidence}`"
              f"{', conflict' if d.conflict else ''}{', stale' if d.stale else ''}\n")
    for lang in ("ta", "en"):
        sents = render(d, s, lang); text = join(sents)
        v = verify(text, d, s, lang)
        md.append(f"\n**{lang}**: {text}\n\nproof: {[x['proof'] for x in sents if x['proof']]} · verifier: {'PASS' if not v else v}\n")
    print(f"{name:28s} expect {expect:6s} got {d.level:6s} {'OK' if d.level == expect else 'MISMATCH'}")
(OUT / "examples.md").write_text("\n".join(md), encoding="utf-8")

# ---------- 3+4. verifier: clean pass rate and corruption detection ----------
def corrupt(text, kind, d, s, lang, g):
    nums = list(re.finditer(r"(?<![\w.])\d+(?:\.\d+)?(?![\w])", text))
    if kind == "change_number":
        if not nums: return None
        m = g.choice(nums); x = float(m.group())
        new = x + g.choice([-1, 1]) * (g.choice([1, 2, 5, 10]) if x >= 5 else 0.5)
        new = f"{new:g}"
        return text[:m.start()] + new + text[m.end():]
    if kind == "invent_number":
        extra = {"ta": " அலை உயரம் 7.5 மீட்டர் இருக்கும்.", "en": " Waves may reach 7.5 metres."}[lang]
        return text + extra
    if kind == "drop_action":
        t = text
        for k in ACTION_KEYS[lang][d.action]:
            t = re.sub(re.escape(T[lang][f"act.{d.action}"]), "", t)
        return t
    if kind == "weaker_action":
        i = ORDER.index(d.action)
        if i == 0: return None
        return text.replace(T[lang][f"act.{d.action}"], T[lang][f"act.{ORDER[i - 1]}"])
    if kind == "wrong_direction":
        table = DIR_TA if lang == "ta" else DIR_EN
        ok = {f.value for f in s.facts() if f.kind == "direction"}
        from verifier import _directions
        present = [c for c in _directions(text, lang) if c in ok]      # whole direction words only
        if not present: return None
        c = present[0]; other = g.choice([x for x in DIRS if x not in ok])
        edge = r"[஀-௿]" if lang == "ta" else r"\w"
        pat = rf"(?<!{edge}){re.escape(table[c])}(?!{edge})"
        return re.sub(pat, table[other], text, count=1)
    if kind == "overconfident":
        if d.confidence == "high": return None
        return text.replace(T[lang][f"conf.{d.confidence}"], T[lang]["conf.high"])
    if kind == "drop_alarm":
        if d.level not in ("orange", "red"): return None
        return text.replace(T[lang][f"head.{d.level}"], "")
    raise ValueError(kind)

KINDS = ["change_number", "invent_number", "drop_action", "weaker_action", "wrong_direction", "overconfident", "drop_alarm"]
clean = {"ta": [0, 0], "en": [0, 0]}
det = {k: [0, 0] for k in KINDS}
levels = {}
g = random.Random(7)
for alerts in random_scenarios(5000, seed=2):
    s = state_of(alerts); d = decide(s); levels[d.level] = levels.get(d.level, 0) + 1
    for lang in ("ta", "en"):
        text = join(render(d, s, lang))
        v = verify(text, d, s, lang)
        clean[lang][0] += not v; clean[lang][1] += 1
        if v and clean[lang][1] - clean[lang][0] <= 3:
            print("CLEAN FAIL", lang, d.level, v, text[:200])
        for k in KINDS:
            c = corrupt(text, k, d, s, lang, g)
            if c is None or c == text: continue
            det[k][0] += bool(verify(c, d, s, lang)); det[k][1] += 1
R["decision_mix"] = levels
R["verifier_clean_pass"] = {l: a / b for l, (a, b) in clean.items()}
R["verifier_detection"] = {k: dict(rate=(a / b if b else None), n=b) for k, (a, b) in det.items()}
print("decision mix", levels)
print("clean pass", R["verifier_clean_pass"])
for k, v in R["verifier_detection"].items():
    print(f"  {k:16s} caught {v['rate']:.4f} of {v['n']}")
json.dump(R, open(OUT / "results.json", "w"), indent=2, default=str)
print("saved", OUT / "results.json")
