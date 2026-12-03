"""End-to-end SeaVoice turn, as it will run on the phone.

  coded alert(s) -> decode (CRC) -> sea-state for this boat -> rule decision
  -> retrieve guideline -> speaker (LM via llama.cpp server if available, else template)
  -> verify (Phase 1) -> retry -> template fallback -> speakable Tamil -> TTS (if available)

Every turn returns a record with the text, its proof, which path produced it, and the
speakable form. Nothing unverified is ever returned for speech.

Usage:
  python pipeline.py demo                 # runs the named scenarios with the template speaker
  python pipeline.py <ALERT_CODE> [...]   # 40-character coded alerts, Tamil output
"""
import json, sys, time, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent
for p in ("phase1_signal", "phase2_speak"):
    sys.path.insert(0, str(HERE.parents[0] / p))
from codec import decode, from_text, encode, to_text, CodecError     # noqa: E402
from seastate import SeaState                                       # noqa: E402
from risk import decide                                             # noqa: E402
from render import render, to_text as join                          # noqa: E402
from verifier import verify                                         # noqa: E402
from scenarios import BOAT, NOW, named                              # noqa: E402
from paraphrase import slot_values, fill                            # noqa: E402
from render import DIR_TA, DIR_EN, _fmt                             # noqa: E402
import guides                                                       # noqa: E402
from tamil_numbers import speakable                                 # noqa: E402


class LMSpeaker:
    """slot-pointer model behind a llama.cpp server (Phase 2 adapter merged, Q4_K_M)."""
    def __init__(self, url="http://127.0.0.1:8080"):
        self.url = url

    def available(self):
        try:
            return json.load(urllib.request.urlopen(self.url + "/health", timeout=1)).get("status") == "ok"
        except Exception:
            return False

    def __call__(self, prompt, temp=0.0, seed=0):
        body = json.dumps({"prompt": prompt, "n_predict": 320, "temperature": temp, "seed": seed,
                           "stop": ["<|im_end|>"]}).encode()
        req = urllib.request.Request(self.url + "/completion", body, {"Content-Type": "application/json"})
        return json.load(urllib.request.urlopen(req, timeout=60))["content"].strip()


def turn(codes, lang="ta", lat=BOAT[0], lon=BOAT[1], now=NOW, speaker=None, chat_prompt=None):
    t0 = time.time(); rec = {"rejected_messages": []}
    s = SeaState(lat, lon, now)
    for c in codes:
        try:
            s.add(decode(from_text(c)))
        except CodecError as e:                      # corrupted broadcast: ignore it, but say so in the log
            rec["rejected_messages"].append(str(e))
    d = decide(s)
    rec.update(level=d.level, action=d.action, confidence=d.confidence, conflict=d.conflict, stale=d.stale)
    template = render(d, s, lang); text, path, proof = join(template), "template", [x["proof"] for x in template]
    if speaker is not None and chat_prompt is not None and speaker.available():
        S = slot_values(d, s); D = DIR_TA if lang == "ta" else DIR_EN
        disp = {k: (D[f.value] if k.startswith("DIR") else _fmt(f.value)) for k, f in S.items()}
        for attempt, temp in enumerate((0.0, 0.7, 0.7)):
            out = fill(speaker(chat_prompt(d, s, lang), temp, attempt), disp, lang)
            if not verify(out, d, s, lang) and "{" not in out:
                text, path, proof = out, f"model (attempt {attempt + 1})", sorted(f.fid for f in S.values())
                break
    assert not verify(text, d, s, lang), "unverified text must never reach the speaker"
    rec.update(text=text, path=path, proof=proof, speech=speakable(text) if lang == "ta" else text,
               latency_ms=round(1000 * (time.time() - t0), 1))
    return rec


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] != "demo":
        print(json.dumps(turn(sys.argv[1:]), ensure_ascii=False, indent=2)); sys.exit()
    for name, (alerts, _) in named().items():
        codes = [to_text(encode(a)) for a in alerts]
        if name == "gaja_like":                        # also show a corrupted broadcast being rejected
            bad = list(codes[0]); bad[5] = "A" if bad[5] != "A" else "B"; codes.append("".join(bad))
        r = turn(codes)
        print(f"\n[{name}] {r['level']} / {r['action']} via {r['path']} in {r['latency_ms']} ms"
              f"{' | rejected: ' + str(r['rejected_messages']) if r['rejected_messages'] else ''}")
        print("  codes :", codes[:2])
        print("  speak :", r["speech"])
