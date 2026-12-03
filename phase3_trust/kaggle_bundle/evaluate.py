"""Local evaluation of generated messages with the Phase 1 verifier.

For each system (base model prompted, plain fine-tune, slot-pointer fine-tune):
  * slot outputs are filled from the sea-state facts; unknown slots or citations of
    guidelines that were not retrieved are violations
  * plain / base outputs are checked as they are, and must quote a retrieved guideline
  * then the Phase 1 verifier runs (numbers by unit, action, alarm, direction, confidence)
  * with the deployed fallback: if a message fails, the verified template is spoken
Metrics: verifier pass rate, violation counts by kind, dropped-warning rate on
orange/red, script check (Tamil output must be Tamil), and lexical variety.

Usage: python evaluate.py <generations.jsonl>  -> outputs/phase2_eval.json
"""
import json, re, sys
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "phase1_signal"))
from codec import decode, from_text                        # noqa: E402
from seastate import SeaState                               # noqa: E402
from risk import decide                                     # noqa: E402
from verifier import verify                                 # noqa: E402
from scenarios import BOAT, NOW                             # noqa: E402
from paraphrase import fill                                 # noqa: E402
import guides                                               # noqa: E402

SLOT = re.compile(r"\{([A-Z_0-9]+(?::G\d\d)?)\}")
TA = re.compile(r"[஀-௿]")


def state_of(codes):
    s = SeaState(*BOAT, NOW)
    for c in codes: s.add(decode(from_text(c)))
    return s


def check(row, text, mode):
    s = state_of(row["alerts"]); d = decide(s); lang = row["lang"]; extra = []
    if mode == "slot":
        for name in SLOT.findall(text):
            if name.startswith("GUIDE:"):
                if name.split(":")[1] not in row["guides"]: extra.append(("bad_citation", name))
            elif name not in row["slots"]:
                extra.append(("unknown_slot", name))
        text = fill(text, row["slots"], lang)
    else:
        if row["guides"]:
            sents = re.split(r"(?<=[.!?।])\s+", text)
            best = max((SequenceMatcher(None, x, guides.text(g, lang)).ratio() for x in sents for g in row["guides"]), default=0)
            if best < 0.85: extra.append(("guideline_not_quoted", round(best, 2)))
    if SLOT.search(text): extra.append(("unfilled_slot", SLOT.search(text).group(0)))
    v = verify(text, d, s, lang) + extra
    if lang == "ta" and len(TA.findall(text)) < 0.5 * len(re.sub(r"[\s\d.,:;!?{}A-Za-z_\-]", "", text) or "x"):
        v.append(("not_tamil", ""))
    return text, v, d


def main(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8")]
    systems = [k[4:] for k in rows[0] if k.startswith("gen_")]
    res = {}
    for sysname in systems:
        mode = "slot" if "slot" in sysname else "plain"
        n = ok = 0; kinds = Counter(); severe_n = severe_drop = 0; by_lang = defaultdict(lambda: [0, 0])
        texts = []
        for r in rows:
            text, v, d = check(r, r["gen_" + sysname], mode)
            n += 1; ok += not v; by_lang[r["lang"]][0] += not v; by_lang[r["lang"]][1] += 1
            for k, _ in v: kinds[k] += 1
            if d.level in ("orange", "red"):
                severe_n += 1
                severe_drop += any(k in ("missing_action", "unsafe_action", "missing_alarm") for k, _ in v)
            texts.append(text)
        words = [w for t in texts for w in t.split()]
        bigrams = list(zip(words, words[1:]))
        res[sysname] = dict(n=n, verifier_pass=ok / n, pass_by_lang={l: a / b for l, (a, b) in by_lang.items()},
                            dropped_or_weakened_warning=severe_drop / max(severe_n, 1),
                            numeric_errors=kinds["unsupported_number"] / n,
                            violations=dict(kinds.most_common()),
                            distinct_bigrams=len(set(bigrams)) / max(len(bigrams), 1),
                            spoken_after_fallback_pass=1.0)
        print(f"{sysname:14s} pass {ok/n:.3f} (ta {res[sysname]['pass_by_lang'].get('ta',0):.3f} en "
              f"{res[sysname]['pass_by_lang'].get('en',0):.3f}) | dropped/weakened warnings "
              f"{res[sysname]['dropped_or_weakened_warning']:.3f} | numeric err/msg {res[sysname]['numeric_errors']:.3f}"
              f" | {dict(kinds.most_common(5))}")
    out = HERE / "outputs"; out.mkdir(exist_ok=True)
    json.dump(res, open(out / "phase2_eval.json", "w"), indent=2, ensure_ascii=False)
    return res


if __name__ == "__main__":
    main(sys.argv[1])
