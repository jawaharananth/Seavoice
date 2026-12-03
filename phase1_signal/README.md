# Phase 1: Signal (codec, sea-state graph, rule engine, verified speech, verifier)

Everything in this phase is deterministic. It is the safety backbone that the Phase 2 language model must sit inside: rules decide, the model only phrases, and a verifier checks every sentence before it is spoken.

## Components

| File | Layer | What it does |
|---|---|---|
| `codec.py` | L1 | 25-byte binary alert (40 characters as text) with version and CRC-16. Types: cyclone, high wave, potential fishing zone, squall, tsunami, all-clear. **Modelled on** INCOIS GEMINI's one-way satellite messages; the real GEMINI format is not public, so this is a stand-in to be swapped later. |
| `seastate.py` | L2 | Typed facts for *this* boat: which alerts cover its position, which are expired, which disagree. |
| `risk.py` | L3 | Wind, wave and cyclone rules give green / yellow / orange / red and an action. Stale data or conflicting alerts push the decision to the **safer** side. Thresholds are a first pass and must be checked against IMD / INCOIS procedures. |
| `render.py` | L5 fallback | Tamil and English templates with slots. Every slot is filled from a fact, and every sentence carries its **proof** (fact ids). |
| `verifier.py` | L6 | Gatekeeper for any generator: numbers bound to their units, the decided action present, no weaker action, alarm header present, directions supported, confidence phrase matching the decision. |
| `scenarios.py` | | A boat off Nagapattinam; named scenarios including Gaja-like (2018), Michaung-like (2023) and Fengal-like (2024) cyclones (rounded approximations of reported intensity, not official bulletins), conflicting alerts, an all-clear contradicting a warning, an expired warning and a low-probability squall; plus a random scenario generator. |

## Results (`python run_phase1.py`)

**Codec** (29,796 random alerts): round trip exact 100%; 25 bytes per alert; random 1 to 3 bit corruptions detected 100% by the checksum.

**Rule engine**: all 10 named scenarios get the expected level, including the conflict (raised to red, low confidence), the all-clear sent while a cyclone warning is valid (stays red) and the expired warning with no update (orange, "no fresh information").

**Verifier**: clean template messages pass 100% in Tamil and English (5,000 random scenarios). Simulated language-model errors injected into those messages:

| Error | Caught |
|---|---|
| invented number | 100% |
| decided action dropped | 100% |
| action weakened (for example "return now" changed to "be careful") | 100% |
| wrong direction | 100% |
| overconfident ("likely" changed to "certain") | 100% |
| alarm header dropped | 100% |
| number changed | 98.95% |

The 1% of changed numbers that slip through are swaps into *another true value of the same unit* (wind 52 km/h written as 57, which is the gust). A checker that only sees the text cannot tell those apart. That is why Phase 2 uses **slot-pointer generation**: the model writes `{WIND}` and `{GUST}`, and the real values are filled in afterwards, so it cannot swap or invent numbers at all.

Fixes made during evaluation (kept honest in git history): English "Likely fishing zone" was misread as a confidence phrase; the alarm word also appeared inside "This warning holds", so the check now requires the explicit header; numbers are bound to their units; a leading minus is caught.

## Example (Gaja-like scenario)

> **ta**: அபாயம்! புயல் எச்சரிக்கை உள்ளது, உங்களுக்கு கிழக்கு திசையில். காற்று மணிக்கு 100 கி.மீ. வேகத்தில் வீசும், சில நேரம் 120 கி.மீ. வரை. அலை உயரம் 5 மீட்டர் வரை இருக்கும். உடனே அருகிலுள்ள துறைமுகத்துக்குத் திரும்புங்கள். இந்தத் தகவல் உறுதியானது. இந்த எச்சரிக்கை இன்னும் 22 மணி நேரம் அமலில் இருக்கும்.
>
> **en**: Danger! There is a cyclone warning, to your east. Wind will blow at 100 km per hour, gusting to 120. Waves will be up to 5 metres high. Return to the nearest harbour now. This information is certain. This warning holds for 22 more hours.
>
> proof: `m4.dir`, `m4.wind + m4.gust`, `m4.wave`, `m4.valid`; verifier: PASS

All ten scenarios are in [outputs/examples.md](outputs/examples.md).

## Limits

- The codec is a stand-in for the real GEMINI / NavIC message formats.
- Thresholds are a first pass, not yet checked against official operating procedures.
- Tamil templates need review by native-speaking fishers for coastal dialect and register.
- The verifier is rule-based; Phase 2 adds slot pointers so the model never writes numbers itself.
