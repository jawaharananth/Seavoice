# Phase 2: Speak (small language model inside the safety frame)

## Question (H1)

Can a small model write natural Tamil and English safety messages **without** inventing numbers, dropping warnings or changing the action? Three systems, same inputs:

| System | What the model writes |
|---|---|
| **base** | Qwen3-1.7B, prompted only, no fine-tuning |
| **plain** | LoRA fine-tune that writes the real numbers, directions and guideline text itself |
| **slot** | LoRA fine-tune that writes **slot pointers** (`{WIND}`, `{DIR_1}`, `{GUIDE:G05}`); code fills in the values afterwards, so the model cannot invent or swap them |

## Pieces

| File | Role |
|---|---|
| `guides.py` | L4: 11 short safety guidelines in Tamil and English, number-free and direction-free so they cannot contradict an alert; tag-based retrieval, each with an id for citation. Paraphrased general advice, to be replaced by official TN Fisheries / NDMA wording. |
| `paraphrase.py` | Targets with variety: connecting words vary (2 to 3 variants per sentence), but the **safety lexicon is fixed** (alarm headers, action phrases, confidence phrases). Builds both the slot form and the plain form of each message. |
| `make_data.py` | 1,600 random scenarios x 2 languages = 3,200 training examples; 200 held-out random + 10 named scenarios x 2 languages = 420 test prompts. Each row keeps the coded alerts so the exact sea state can be rebuilt. |
| `kaggle/train_speak.py` | Kaggle T4: base generation, LoRA (r=16, all projection layers, 1 epoch) for plain and slot, greedy generation on the test prompts |
| `evaluate.py` | Local: fill slots, reject unknown slots and citations of guidelines that were not retrieved, check that plain outputs quote a retrieved guideline, then run the Phase 1 verifier; also a Tamil-script check and lexical variety |

Sanity check: the reference targets themselves pass the full evaluation 100% (slot and plain), so any failure below comes from the model.

## Results

Kaggle T4, Qwen3-1.7B, 420 held-out test prompts (210 Tamil, 210 English), greedy decoding. LoRA training: plain 32 min, slot 29 min.

| System | Verifier pass | Tamil | English | Dropped or weakened warnings (orange/red) | Invented numbers |
|---|---|---|---|---|---|
| base (prompted only) | **0.0%** | 0.0% | 0.0% | **100%** | 0 |
| plain LoRA | 90.0% | 80.0% | 100% | 0% | 0 |
| **slot LoRA** | **99.0%** | **98.1%** | **100%** | **0%** | **0** |

What failed:

- **base**: drops the action (356 of 420), the alarm word (198) and the confidence phrase (198), and does not quote any retrieved guideline (149). Example (red alert, English): *"If you are in danger at sea, return now. Stay safe."* It sounds fine and leaves out the wind, the waves and the certainty. This is the failure the whole design is built against.
- **plain**: safety content always correct, but in Tamil it often paraphrases the guideline instead of quoting it (42 cases), so the citation check fails.
- **slot**: only 4 failures in 420, all a missing confidence phrase, and every one is caught by the verifier and replaced by the template, so **what is spoken passes 100%**.

**H1 supported:** slot pointers plus the verifier gave zero dropped warnings and zero numeric errors. Lexical variety is about the same as plain (distinct bigrams 0.091 vs 0.097), so the safety did not cost fluency.

Raw data: `outputs/generations.jsonl`, scores: `outputs/phase2_eval.json`. Reproduce: `python evaluate.py outputs/generations.jsonl`.
