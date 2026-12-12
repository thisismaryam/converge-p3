"""Search over the chunks (friday-w12, POST /search). BM25 from week 11, done for you.

Swap in your week 11 hybrid search if it fits your host: meaning search loads a model (and torch), which may not
fit in a free host's memory. POST /search must return exactly k results, best first, each with a score, so pages
that share no word with the question still fill the list, with score 0.
"""
import math
from collections import Counter

from friday.notes.chunks import words

_index = {}


def build_index(chunks):
    tf = {cid: Counter(words(c["text"])) for cid, c in chunks.items()}
    df = Counter()
    for counts in tf.values():
        df.update(set(counts))
    lengths = {cid: sum(c.values()) for cid, c in tf.items()}
    avgdl = (sum(lengths.values()) / len(tf)) if tf else 0.0
    return {"N": len(tf), "df": df, "tf": tf, "len": lengths, "avgdl": avgdl}


def bm25(question, cid, index, k1=1.5, b=0.75):
    tf, dl, avgdl = index["tf"][cid], index["len"][cid], index["avgdl"] or 1.0
    score = 0.0
    for w in set(words(question)):
        f = tf.get(w, 0)
        if f:
            df = index["df"][w]
            rarity = math.log(1 + (index["N"] - df + 0.5) / (df + 0.5))
            score += rarity * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / avgdl))
    return score


def search(question, chunks, k=5):
    """The k best chunks for the question, best first: [{"chunk_id", "file", "heading", "text", "score"}]."""
    key = id(chunks)
    if key not in _index:
        _index.clear()
        _index[key] = build_index(chunks)
    index = _index[key]
    scored = sorted(((bm25(question, cid, index), cid) for cid in chunks), key=lambda x: (-x[0], x[1]))
    return [{**chunks[cid], "score": round(s, 4)} for s, cid in scored[:k]]
