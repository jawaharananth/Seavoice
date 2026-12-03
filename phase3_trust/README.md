# Phase 3: Trust (how small can it get before it starts lying?)

## Question (H2)

Faithfulness and fluency are different things. As a model is shrunk (fewer parameters, fewer bits), does it keep **sounding** fine while it starts **saying wrong things**? If so, there is a "trust cliff", and the phone build must stay on the safe side of it.

## Experiments (`kaggle/trust_cliff.py`, Kaggle T4, llama.cpp with CUDA)

Configurations: Qwen3-**1.7B** (Phase 2 adapters) and Qwen3-**0.6B** (adapters trained here, same data), each as **plain** and **slot** variants, each at **F16, Q8_0, Q4_K_M, Q3_K_M, Q2_K** in llama.cpp, the same engine the Android build will use. 20 configurations on 140 test prompts (10 named + 60 held-out scenarios, Tamil and English).

| | Measures |
|---|---|
| **E1 trust cliff** | verifier pass rate, numeric errors per message, dropped or weakened warnings on orange/red, fluency (chrF against the reference message), tokens per second, model size |
| **E2 confidence across languages** | for each scenario, does the Tamil message carry the same confidence class as the English one, and is it the one the rule engine decided? |
| **E3 self-repair** | a message that fails verification gets two sampled retries before the verified template is spoken; the template-fallback rate is the real cost of compression |

If the llama.cpp CUDA build fails on Kaggle, the script falls back to transformers at fp16, int8 and nf4 (bitsandbytes) so the experiment still runs.

## Code bundle

`kaggle_bundle/` is a flat copy of the Phase 1 verifier and Phase 2 slot filling (`codec`, `seastate`, `risk`, `render`, `verifier`, `scenarios`, `guides`, `paraphrase`, `evaluate`) plus the 140-prompt test subset, uploaded as a Kaggle dataset so every generation is verified on the GPU machine with exactly the same rules.

## Results

### Run 1: model size at full precision (Kaggle T4, 140 held-out prompts, Tamil and English)

| Model | Verifier pass (greedy) | After 2 retries | Falls back to template | Invented numbers | Dropped warnings | Tamil/English agree on confidence |
|---|---|---|---|---|---|---|
| 1.7B **slot** | 97.9% | 97.9% | 2.1% | 0 | 0 | 93% |
| 1.7B plain | 90.0% | 90.0% | 10.0% | 0 | 0 | 93% |
| 0.6B **slot** | **100%** | 100% | 0% | 0 | 0 | **98%** |
| 0.6B plain | 82.9% | 85.0% | 15.0% | 0 | 0 | 93% |

- **Shrinking the model hurts the plain model, not the slot model.** At 0.6B the plain model starts writing the **wrong direction** (11 of 140 messages) and paraphrasing guidelines (17); the slot model, which never writes directions or numbers itself, passes 100%.
- No configuration invented a number or dropped a warning, and every failure was caught by the verifier, so the spoken output stayed correct (template fallback).
- Fluency is the same across all four (chrF 0.834 to 0.841): **faithfulness moved while fluency did not**, which is exactly why a fluency metric alone would miss the problem (H2).
- With the 0.6B model fitting a 3 GB phone (Phase 4: 11 s per message, 1.6 GB RAM) and passing 100% in slot mode, **0.6B slot is the on-device choice**.

The quantisation half of the experiment (Q8 down to Q2 in llama.cpp, where the "trust cliff" is expected) failed in run 1: the llama.cpp CUDA build failed and the bitsandbytes fallback was outdated on Kaggle. Run 2 points cmake at nvcc, falls back to a CPU llama.cpp build, and upgrades bitsandbytes as a last resort.

Raw: `results/run1_fp16_results.json`.
