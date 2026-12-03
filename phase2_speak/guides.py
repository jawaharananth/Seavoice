"""L4 safety-guideline corpus and on-device retrieval.

Short, number-free, direction-free guidance so a guideline can never contradict the
alert facts. The texts are paraphrased GENERAL sea-safety advice of the kind issued by
fisheries departments and disaster agencies; they must be replaced by the official
Tamil Nadu Fisheries / NDMA wording before real use. Each has an id so spoken advice
can cite it.
"""
import re
from collections import Counter

GUIDES = {
    "G01": (["cyclone", "wind", "wave", "red"],
            "Wear your life jacket and keep it on until you reach the harbour.",
            "துறைமுகம் சேரும் வரை உயிர் காக்கும் மிதவை உடையை அணிந்திருங்கள்."),
    "G02": (["cyclone", "red", "conflict"],
            "Tell the harbour office or your family your position and the number of people on board.",
            "உங்கள் இருப்பிடத்தையும் படகில் உள்ளவர்களின் எண்ணிக்கையையும் துறைமுக அலுவலகத்துக்கோ குடும்பத்துக்கோ தெரிவியுங்கள்."),
    "G03": (["cyclone", "stale", "conflict"],
            "Keep the GEMINI receiver and your phone charged and switched on for new messages.",
            "புதிய செய்திகளுக்காக GEMINI கருவியையும் கைபேசியையும் சார்ஜ் செய்து இயக்கத்தில் வைத்திருங்கள்."),
    "G04": (["wave", "orange"],
            "Avoid crossing the surf near river mouths and sandbars when waves are high.",
            "அலைகள் உயரமாக இருக்கும்போது ஆற்று முகத்துவாரம், மணல் திட்டு அருகே அலையைக் கடக்க முயல வேண்டாம்."),
    "G05": (["wave", "wind", "orange"],
            "Secure nets and loose equipment on deck so they are not washed away.",
            "அலை அடித்துச் செல்லாமல் இருக்க வலைகளையும் தளத்தில் உள்ள பொருட்களையும் கட்டி வையுங்கள்."),
    "G06": (["wind", "yellow", "orange"],
            "Lower the sails and reduce speed in strong gusts.",
            "பலத்த காற்றில் பாய்களை இறக்கி, வேகத்தைக் குறையுங்கள்."),
    "G07": (["cyclone", "stale"],
            "After a storm, wait for the official all-clear before setting out again.",
            "புயலுக்குப் பிறகு, அதிகாரப்பூர்வ அனுமதி வந்த பிறகே மீண்டும் கடலுக்குப் புறப்படுங்கள்."),
    "G08": (["green", "pfz", "yellow"],
            "Carry drinking water, a torch and a charged phone on every trip.",
            "ஒவ்வொரு பயணத்திலும் குடிநீர், டார்ச், சார்ஜ் செய்த கைபேசி எடுத்துச் செல்லுங்கள்."),
    "G09": (["pfz", "green"],
            "Mark the fishing zone position on your GPS before leaving.",
            "புறப்படும் முன் மீன் பிடி பகுதியின் இருப்பிடத்தை GPS கருவியில் குறித்து வையுங்கள்."),
    "G10": (["conflict", "stale"],
            "When messages disagree or are old, ask the harbour office or nearby boats on the radio.",
            "செய்திகள் முரண்பட்டாலோ பழையதாக இருந்தாலோ, வானொலியில் துறைமுக அலுவலகத்தையோ அருகிலுள்ள படகுகளையோ கேளுங்கள்."),
    "G11": (["yellow", "wind"],
            "Stay within sight of other boats and keep the radio on.",
            "மற்ற படகுகள் கண்ணுக்குத் தெரியும் தூரத்திலேயே இருங்கள், வானொலியை இயக்கத்தில் வைத்திருங்கள்."),
}


def query_tags(decision):
    tags = [c for c, _ in decision.reasons] + [decision.level]
    if decision.pfz:
        tags.append("pfz")
    return tags


def retrieve(decision, k=2):
    """tag-overlap scoring (BM25-like weighting by tag rarity); ties broken by id."""
    df = Counter(t for tags, _, _ in GUIDES.values() for t in tags)
    q = query_tags(decision)
    scored = []
    for gid, (tags, _, _) in GUIDES.items():
        s = sum(1.0 / df[t] for t in set(q) & set(tags))
        if s > 0:
            scored.append((-s, gid))
    return [gid for _, gid in sorted(scored)[:k]]


def text(gid, lang):
    return GUIDES[gid][1 if lang == "en" else 2]
