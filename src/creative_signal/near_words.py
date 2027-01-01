"""Which ads share words that few other ads have. It orders what to read first, no more.

The name of a collection, a town or an offer says more about two ads than a word that most
of them use. A word that half of the ads have says nothing at all. Nothing here decides if
two ads are alike, and nobody gets to see a score.
"""

from collections import Counter
from math import fsum, log, sqrt

from .ad_groups import tokens
from .quotes import given

QUOTED = ("ocr", "speech")  # What a reader wrote down from the picture or the sound.


def words(ad):
    """What an ad says, also in its picture as far as somebody quoted that."""
    rows = (ad.get("vision") or {}).get("evidence") or ()
    quotes = [row["note"] for row in rows if row["source"] in QUOTED]
    said = [given(field, ad.get(field)) for field in ("headline", "text")]
    return {*tokens(*said, *quotes)}


def order(new, ads):
    """The names of the ads that share such words with this one, the closest first.

    A long text shares more words by chance, so its own length counts against it.
    """
    mine, every = words(new), {name: words(ad) for name, ad in ads.items()}
    used = Counter(word for said in every.values() for word in said)
    rare = lambda n: max(0, log((len(every) - n + 0.5) / (n + 0.5)))
    weight = {word: rare(n) for word, n in used.items()}
    near = {}
    for name, said in every.items():
        shared = fsum(weight[word] for word in said & mine)
        if shared > 0:
            near[name] = shared / sqrt(fsum(weight[word] for word in said))
    return sorted(near, key=lambda name: (-near[name], name))
