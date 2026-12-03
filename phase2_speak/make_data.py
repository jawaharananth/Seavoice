"""Build Kaggle training/eval files.

train.jsonl : 1600 random scenarios x {ta, en}; each row has the prompt and BOTH targets
              (slot form and plain form)
eval.jsonl  : 200 held-out random scenarios + 10 named scenarios x {ta, en}
Each row also stores the scenario (as coded alerts) so evaluation can rebuild the exact
sea state locally and run the Phase 1 verifier.
"""
import json, random, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[0] / "phase1_signal"))
from codec import encode, decode, to_text                 # noqa: E402
from seastate import SeaState                              # noqa: E402
from risk import decide                                    # noqa: E402
from scenarios import random_scenarios, named, BOAT, NOW   # noqa: E402
from paraphrase import build, slot_values                 # noqa: E402
from render import DIR_TA, DIR_EN, _fmt                    # noqa: E402
import guides                                              # noqa: E402

OUT = HERE / "kaggle_data"; OUT.mkdir(exist_ok=True)
SYSTEM = ("You write short sea-safety voice messages for fishers. Use ONLY the facts given. "
          "Never change the risk level, the action or the confidence.")


def state_of(alerts):
    s = SeaState(*BOAT, NOW)
    for a in alerts: s.add(decode(encode(a)))
    return s


def prompt(decision, state, lang, gids):
    S = slot_values(decision, state)
    facts = "; ".join(f"{k}={(_fmt(f.value) if not k.startswith('DIR') else f.value)}" for k, f in S.items()) or "none"
    gl = " | ".join(f"{g}: {guides.text(g, lang)}" for g in gids) or "none"
    return (f"LANGUAGE: {'Tamil' if lang == 'ta' else 'English'}\n"
            f"RISK: {decision.level}\nACTION: {decision.action}\nCONFIDENCE: {decision.confidence}\n"
            f"CONFLICT: {'yes' if decision.conflict else 'no'}\nSTALE: {'yes' if decision.stale else 'no'}\n"
            f"FACTS: {facts}\nGUIDELINES: {gl}\n"
            f"Write the message.")


def rows(scen_list, rng, tag):
    out = []
    for i, alerts in enumerate(scen_list):
        s = state_of(alerts); d = decide(s)
        for lang in ("ta", "en"):
            slot_t, plain_t, disp, gids = build(d, s, lang, rng)
            out.append(dict(id=f"{tag}{i}_{lang}", lang=lang, system=SYSTEM, prompt=prompt(d, s, lang, gids),
                            target_slot=slot_t, target_plain=plain_t, slots=disp, guides=gids,
                            alerts=[to_text(encode(a)) for a in alerts], level=d.level))
    return out


if __name__ == "__main__":
    rng = random.Random(0)
    train = rows(random_scenarios(1600, seed=11), rng, "tr")
    ev = rows(random_scenarios(200, seed=99), rng, "ev") + rows([a for a, _ in named().values()], rng, "nm")
    for name, data in [("train.jsonl", train), ("eval.jsonl", ev)]:
        with open(OUT / name, "w", encoding="utf-8") as f:
            for r in data: f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print("train", len(train), "eval", len(ev))
    print(train[3]["prompt"]); print("SLOT :", train[3]["target_slot"]); print("PLAIN:", train[3]["target_plain"])
