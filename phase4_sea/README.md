# Phase 4: Sea (from coded alert to Tamil voice on a cheap phone)

## Questions

- Is a small model fast enough, and small enough in memory, for a 3 to 4 GB Android phone with no network?
- Can an offline Tamil voice say the message so that a listener actually hears the numbers and the action?

## Pieces

| File | Role |
|---|---|
| `pipeline.py` | One turn end to end: coded alerts → CRC check → sea state → rules → template or LM → verifier (two retries, then template) → speakable text. A corrupted code is rejected by CRC. The non-LM path runs in under 4 ms. |
| `tamil_numbers.py` | `speakable()`: turns digits, decimals, units and English names into spoken Tamil words (120 → நூற்றி இருபது, 2.5 → இரண்டு புள்ளி ஐந்து, கி.மீ. → கிலோமீட்டர்). Needed because the Tamil TTS cannot voice digits. |
| `kaggle/phone_bench.py` | Kaggle CPU limited to 4 threads as a phone stand-in. A: llama.cpp speed and RAM for Qwen3 1.7B and 0.6B at Q8_0, Q4_K_M, Q3_K_M. B: MMS-TTS Tamil (VITS). C: listening test, TTS → MMS-1b-all Tamil ASR → did the numbers and action survive? |
| `ANDROID.md` | Build plan for the phone app (design only, not built). |

## Results

**A. Speed and memory** (330-token prompt, 160-token message; x86 CPU, 4 threads):

| Model | File | Generate tok/s | Time for one message | Peak RAM |
|---|---|---|---|---|
| 1.7B Q8_0 | 1.83 GB | 8.2 | 31.3 s | 2.79 GB |
| 1.7B Q4_K_M | 1.11 GB | 11.1 | 24.3 s | 2.74 GB |
| 1.7B Q3_K_M | 0.94 GB | 9.7 | 25.9 s | 2.21 GB |
| 0.6B Q8_0 | 0.64 GB | 16.8 | 14.0 s | 1.63 GB |
| **0.6B Q4_K_M** | **0.40 GB** | **21.6** | **11.0 s** | **1.61 GB** |
| 0.6B Q3_K_M | 0.35 GB | 20.6 | 11.0 s | 1.45 GB |

Only the 0.6B models fit comfortably in a 3 GB phone; the 1.7B models need about 2.7 GB. The template path speaks at once, so the LM only improves wording and never delays a warning.

**B. Tamil voice.** MMS-TTS Tamil runs at real-time factor 0.57 on 4 threads (a 10 s message takes 5.7 s to synthesise). It has no symbol for the digit 8 and reads digits badly; 4.4% of characters in a verified message are ones it cannot voice.

**C. Listening test** (70 messages, 2 forms each, Tamil ASR as the listener):

| Text sent to TTS | Character error | Numbers heard correctly | Action heard |
|---|---|---|---|
| raw verified text (digits) | 15.5% | **2.3%** | 97.1% |
| **speakable text** (`tamil_numbers.py`) | **8.0%** | **71.9%** | **100%** |

Spelling numbers out raises numbers heard from 2% to 72% and halves the error rate. Samples: `outputs/v4/sample_*_raw.wav` vs `sample_*_speakable.wav`.

## Limits (stated plainly)

- Kaggle x86 CPU with 4 threads is a stand-in, not an ARM phone; real phone speed, battery and loudness at sea are still unmeasured.
- The ASR is a proxy for a listener, not a fisher. 28% of numbers still mis-heard means numbers should also be shown on screen in large text and repeated.
- Tamil wording still needs native-speaker and coastal-dialect review.
