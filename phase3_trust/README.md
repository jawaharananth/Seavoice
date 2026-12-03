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

(filled in after the Kaggle run)
