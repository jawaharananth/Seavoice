# SeaVoice on Android: build plan

Status: **design, not built or tested on a phone yet.** Each layer names an existing component, so the build is wiring work rather than research.

| Layer | Component | Notes |
|---|---|---|
| Alert input | Bluetooth (classic SPP or BLE) from the GEMINI / NavIC receiver; SMS near shore; manual entry of the 40-character code | The receiver's real protocol is not public; `phase1_signal/codec.py` is the stand-in |
| Codec, sea state, rules, verifier, templates | Kotlin port of `phase1_signal/` (pure logic, no ML) | Must match the Python reference exactly; the Python test suite becomes the Kotlin unit-test oracle |
| Retrieval | The guideline records as bundled JSON, tag scoring as in `phase2_speak/guides.py` | No embedding model needed at this size |
| Speaker (LM) | llama.cpp Android build (`llama.android` example / JNI), merged slot LoRA, GGUF at the precision Phase 3 shows is safe | Phase 3 picks size and bit-width; Phase 4 measures speed and memory |
| Verifier gate | Kotlin port of `verifier.py`; two retries, then template | The template path needs no model, so warnings still work if the LM is slow or fails to load |
| Speech text | Kotlin port of `tamil_numbers.py` | Required: Tamil TTS cannot voice digits |
| Tamil TTS | MMS-TTS Tamil (VITS) exported to ONNX, run with sherpa-onnx or ONNX Runtime Mobile | Fully offline |
| Voice questions (later) | Tamil ASR (MMS / IndicConformer class) | Phase 4 uses ASR only to test what a listener hears |
| UI | One large "listen again" button, colour band for the risk level, large text readable in sunlight; repeats a red warning every few minutes | To be designed with fishers |

## Device targets

- 3 to 4 GB RAM Android phones, no network.
- The warning path (rules, template, TTS) must work even when the LM is not loaded.
- Battery: the LM runs only when a new alert arrives or the user asks; only the Bluetooth listener runs in the background.

## Needed before any field use

- The real GEMINI / NavIC message format from INCOIS / ISRO.
- Thresholds and wording validated with IMD, INCOIS and the Tamil Nadu Fisheries Department.
- Native-speaker review of the Tamil, including coastal dialect.
- Measurements on a real low-cost ARM phone (speed, memory, battery, loudness at sea).
