import re
from typing import List

CONCEPT_MAP = {
    "beach": [
        "beach",
        "beaches",
        "ocean",
        "oceans",
        "sea",
        "seas",
        "sand",
        "sandy",
        "coast",
        "coastal",
        "shore",
        "palm",
        "palms",
        "tropical",
        "waves",
        "water",
    ],
    "dog": [
        "dog",
        "dogs",
        "retriever",
        "retrievers",
        "puppy",
        "puppies",
        "canine",
        "canines",
        "pet",
        "pets",
        "animal",
        "animals",
        "fur",
        "golden",
        "hound",
    ],
    "cat": ["cat", "cats", "kitten", "kittens", "feline", "felines", "pet", "pets", "whiskers"],
    "coffee": [
        "coffee",
        "coffees",
        "latte",
        "lattes",
        "espresso",
        "cup",
        "cups",
        "cappuccino",
        "cafe",
        "drink",
        "drinks",
        "table",
        "tables",
        "workspace",
        "workspaces",
        "desk",
    ],
    "portrait": [
        "portrait",
        "portraits",
        "person",
        "persons",
        "people",
        "woman",
        "women",
        "man",
        "men",
        "girl",
        "girls",
        "face",
        "faces",
        "smile",
        "smiling",
        "lifestyle",
    ],
    "sunset": [
        "sunset",
        "sunsets",
        "golden hour",
        "dusk",
        "evening",
        "sunlight",
        "warm",
        "amber",
        "glow",
    ],
    "nature": [
        "nature",
        "trees",
        "tree",
        "park",
        "parks",
        "grass",
        "grassy",
        "leaves",
        "leaf",
        "autumn",
        "foliage",
        "outdoors",
        "outdoor",
        "greenery",
    ],
    "edited": [
        "v1",
        "v2",
        "v3",
        "cyberpunk",
        "studio",
        "watercolor",
        "vintage",
        "noir",
        "edit",
        "edits",
        "edited",
        "preset",
        "reversion",
    ],
}


def stem_word(w: str) -> str:
    """Lightweight morphological stemmer for English search tokens."""
    w = w.lower().strip()
    irregulars = {
        "leaves": "leaf",
        "leafs": "leaf",
        "women": "woman",
        "men": "man",
        "people": "person",
        "children": "child",
        "puppies": "puppy",
        "beaches": "beach",
    }
    if w in irregulars:
        return irregulars[w]
    if len(w) <= 3:
        return w
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    if w.endswith("es") and len(w) > 4:
        if w.endswith(("shes", "ches", "sses", "xes", "zes")):
            return w[:-2]
        return w[:-1]
    if w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        return w[:-1]
    if w.endswith("ing") and len(w) > 5:
        return w[:-3]
    if w.endswith("ed") and len(w) > 4:
        return w[:-2]
    return w


def re_tokenize(text: str) -> List[str]:
    """Helper to split string into tokens without punctuation."""
    return re.findall(r"\b[a-zA-Z0-9_-]+\b", text.lower())


def strip_prefixes(clean_query: str) -> str:
    # 1. Clean conversational query prefixes repeatedly
    stripped_query = clean_query
    changed = True
    prefixes = [
        "show me the ones with a ",
        "show me the ones with ",
        "show me images of ",
        "show me pictures of ",
        "show me photos of ",
        "show me images with ",
        "show me photos with ",
        "show me ",
        "find pictures with ",
        "find pictures of ",
        "find photos with ",
        "find photos of ",
        "find images of ",
        "find ",
        "images with ",
        "photos with ",
        "pictures of ",
        "photos of ",
        "images of ",
        "pictures with ",
        "the ones with ",
        "a picture of ",
        "a photo of ",
        "an image of ",
        "pictures with a ",
        "photos with a ",
        "photos of a ",
        "pictures of a ",
        "images of a ",
    ]
    while changed:
        changed = False
        for prefix in prefixes:
            if stripped_query.startswith(prefix):
                stripped_query = stripped_query[len(prefix) :].strip()
                changed = True

    return stripped_query


def expand_terms(clean_query: str, stripped_query: str) -> set[str]:
    STOP_WORDS = {
        "show",
        "me",
        "the",
        "ones",
        "with",
        "a",
        "an",
        "of",
        "in",
        "on",
        "at",
        "by",
        "for",
        "images",
        "image",
        "photos",
        "photo",
        "pictures",
        "picture",
        "find",
        "get",
        "look",
        "that",
        "have",
        "has",
        "had",
        "some",
        "all",
        "and",
        "or",
        "is",
        "are",
        "to",
        "from",
    }
    raw_words = [w for w in re_tokenize(clean_query + " " + stripped_query) if w not in STOP_WORDS]
    query_words = set(raw_words)

    # Expand query words with concept synonyms and stems
    expanded_concepts = set()
    for w in query_words:
        sw = stem_word(w)
        expanded_concepts.add(w)
        expanded_concepts.add(sw)
        for concept, synonyms in CONCEPT_MAP.items():
            synonym_stems = [stem_word(s) for s in synonyms]
            if w == concept or sw == concept or w in synonyms or sw in synonym_stems:
                expanded_concepts.update(synonyms)
                expanded_concepts.update(synonym_stems)

    return expanded_concepts
