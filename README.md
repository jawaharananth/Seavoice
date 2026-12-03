# SeaVoice

**An offline small language model that turns satellite sea alerts into spoken Tamil advice for fishers, and never says anything it cannot prove.**

Mobile coverage ends roughly 10 to 12 km from the coast. Beyond it, fishers can still receive short coded alerts (INCOIS's GEMINI device over the GAGAN satellite, NavIC messaging receivers), but a coded message is not advice. SeaVoice decodes the alert on the phone, decides the risk with fixed rules, and speaks a short message in Tamil. A small language model makes the message natural; a verifier makes sure it is true.

Status (Dec 2026): Phases 1, 2 and 4 done; Phase 3 (trust cliff) running on Kaggle GPU.

## Architecture

```
 GEMINI / NavIC coded alert ──Bluetooth──▶ phone (offline)
   L1 codec (25 bytes, CRC)  →  L2 sea-state graph (facts for THIS boat)
   L3 rule engine: risk level + action      (rules decide; the model never does)
   L4 on-device retrieval over safety guidelines (Tamil / English, cited)
   L5 small LM speaker (Qwen3-1.7B, 4-bit, llama.cpp)
        slot pointers: writes {WIND}, {WAVE}; real values filled in afterwards
        grammar-constrained: warning → why → action → confidence
   L6 verifier: every number, action, direction and confidence checked
        fail → regenerate → fail → verified template   (never speak unverified text)
   L7 calibrated confidence phrases, safer action when data is stale or conflicting
   L8 Tamil text-to-speech; questions by voice
```

## Phases

| Phase | Name | Delivers | Status |
|---|---|---|---|
| 1 | **Signal** | codec, sea-state graph, rule engine, proof-carrying Tamil/English templates, verifier, scenario suite | done |
| 2 | **Speak** | retrieval + small LM with slot pointers (LoRA on GPU): slot 99.0% verifier pass, 0 dropped warnings; base model 0% | done |
| 3 | Trust | faithfulness under compression (how small before it starts lying), calibrated confidence across languages, abstention | running (Kaggle GPU) |
| 4 | **Sea** | end-to-end pipeline, spoken-Tamil numbers, phone-class speed (0.6B Q4: 11 s, 1.6 GB), TTS listening test (numbers heard 2% → 72%); Android plan | done (phone hardware test pending) |

## Hypotheses

- **H1**: slot-pointer generation plus the verifier gives zero dropped warnings and under 1% numeric errors, at the same fluency as a plain fine-tuned model.
- **H2**: faithfulness collapses faster than fluency as the model is compressed; there is a "trust cliff" in bit-width and size, and Phase 3 locates it.

## Safety position

SeaVoice repeats and explains official warnings; it does not replace them. The rule thresholds and the alert format must be validated with IMD, INCOIS and the Tamil Nadu Fisheries Department before any real use.

## Author

A. Jawahar, B.Tech CSE (AI and ML), Sri Ramachandra Faculty of Engineering and Technology, Chennai.
