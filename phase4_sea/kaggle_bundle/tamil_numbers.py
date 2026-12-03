"""Speech normalisation for Tamil text-to-speech.

Many Tamil TTS models (for example MMS-TTS) have no symbols for digits or Latin letters,
so "காற்று மணிக்கு 100 கி.மீ." would be spoken WITHOUT the number. For a safety
message that is a silent failure. This module turns the verified text into a fully
speakable form: numbers to spoken Tamil words, abbreviations expanded, Latin acronyms
transliterated. It runs AFTER verification, deterministically.

Spoken-style forms are used for compounds ("இருபத்தி ஐந்து"), which are clear when heard.
"""
import re

UNITS = ["பூஜ்ஜியம்", "ஒன்று", "இரண்டு", "மூன்று", "நான்கு", "ஐந்து", "ஆறு", "ஏழு", "எட்டு", "ஒன்பது"]
TEENS = ["பத்து", "பதினொன்று", "பன்னிரண்டு", "பதின்மூன்று", "பதினான்கு", "பதினைந்து", "பதினாறு",
         "பதினேழு", "பதினெட்டு", "பத்தொன்பது"]
TENS = {2: ("இருபது", "இருபத்தி"), 3: ("முப்பது", "முப்பத்தி"), 4: ("நாற்பது", "நாற்பத்தி"),
        5: ("ஐம்பது", "ஐம்பத்தி"), 6: ("அறுபது", "அறுபத்தி"), 7: ("எழுபது", "எழுபத்தி"),
        8: ("எண்பது", "எண்பத்தி"), 9: ("தொண்ணூறு", "தொண்ணூற்றி")}
HUNDREDS = {1: ("நூறு", "நூற்றி"), 2: ("இருநூறு", "இருநூற்றி"), 3: ("முந்நூறு", "முந்நூற்றி"),
            4: ("நானூறு", "நானூற்றி"), 5: ("ஐந்நூறு", "ஐந்நூற்றி"), 6: ("அறுநூறு", "அறுநூற்றி"),
            7: ("எழுநூறு", "எழுநூற்றி"), 8: ("எண்ணூறு", "எண்ணூற்றி"), 9: ("தொள்ளாயிரம்", "தொள்ளாயிரத்தி")}
THOUSANDS = {1: ("ஆயிரம்", "ஆயிரத்தி"), 2: ("இரண்டாயிரம்", "இரண்டாயிரத்தி"), 3: ("மூன்றாயிரம்", "மூன்றாயிரத்தி"),
             4: ("நான்காயிரம்", "நான்காயிரத்தி"), 5: ("ஐந்தாயிரம்", "ஐந்தாயிரத்தி"), 6: ("ஆறாயிரம்", "ஆறாயிரத்தி"),
             7: ("ஏழாயிரம்", "ஏழாயிரத்தி"), 8: ("எட்டாயிரம்", "எட்டாயிரத்தி"), 9: ("ஒன்பதாயிரம்", "ஒன்பதாயிரத்தி")}
ABBREV = [("கி.மீ.", "கிலோமீட்டர்"), ("கி.மீ", "கிலோமீட்டர்")]
LATIN = {"GEMINI": "ஜெமினி", "GPS": "ஜிபிஎஸ்"}


def int_words(n: int) -> str:
    if n < 0:
        return "கழித்தல் " + int_words(-n)
    if n < 10:
        return UNITS[n]
    if n < 20:
        return TEENS[n - 10]
    if n < 100:
        t, u = divmod(n, 10)
        return TENS[t][0] if u == 0 else f"{TENS[t][1]} {UNITS[u]}"
    if n < 1000:
        h, r = divmod(n, 100)
        return HUNDREDS[h][0] if r == 0 else f"{HUNDREDS[h][1]} {int_words(r)}"
    if n < 10000:
        th, r = divmod(n, 1000)
        return THOUSANDS[th][0] if r == 0 else f"{THOUSANDS[th][1]} {int_words(r)}"
    return " ".join(UNITS[int(d)] for d in str(n))         # read long numbers digit by digit


def number_words(s: str) -> str:
    if "." in s:
        a, b = s.split(".", 1)
        return f"{int_words(int(a))} புள்ளி " + " ".join(UNITS[int(d)] for d in b)
    return int_words(int(s))


def speakable(text: str) -> str:
    """verified Tamil text -> text a Tamil TTS model can actually pronounce."""
    for a, b in ABBREV:
        text = text.replace(a, b)
    for a, b in LATIN.items():
        text = re.sub(rf"\b{a}\b", b, text)
    text = re.sub(r"-?\d+(?:\.\d+)?", lambda m: number_words(m.group()), text)
    return re.sub(r"\s+", " ", text).strip()


if __name__ == "__main__":
    for x in ["காற்று மணிக்கு 100 கி.மீ. வேகத்தில் வீசும், சில நேரம் 120 கி.மீ. வரை.",
              "அலை உயரம் 2.5 மீட்டர் வரை இருக்கும்.", "இன்னும் 22 மணி நேரம்.", "ஆழம் சுமார் 40 மீட்டர்.",
              "GEMINI கருவி", "254", "1999", "11", "90", "101"]:
        print(x, "->", speakable(x))
