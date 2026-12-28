"""Small offline BM25 retrieval baseline for repeatable quality experiments.

It does not replace the production semantic index. Accent-aware tokenization
is deliberately simple; stemming and language-specific analysis belong in
separately evaluated configurations.
"""
from collections import Counter
from dataclasses import dataclass
from math import log
import re
import unicodedata


def tokenize(text: str) -> list[str]:
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", text).casefold())


@dataclass(frozen=True)
class Passage:
    evidence_id: str
    text: str


@dataclass(frozen=True)
class RankedPassage:
    evidence_id: str
    score: float


class BM25:
    def __init__(self, passages: list[Passage], k1: float = 1.2, b: float = 0.75):
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("Invalid BM25 parameters")
        self.k1, self.b = k1, b
        self.documents: dict[str, Counter[str]] = {}
        self.df: Counter[str] = Counter()
        for passage in passages:
            if not passage.evidence_id or passage.evidence_id in self.documents:
                raise ValueError("Passage identifiers must be nonempty and unique")
            tokens = Counter(tokenize(passage.text))
            self.documents[passage.evidence_id] = tokens
            self.df.update(tokens.keys())
        self.avg_len = (
            sum(sum(tokens.values()) for tokens in self.documents.values())
            / len(self.documents)
            if self.documents else 0.0
        )

    def search(self, question: str, limit: int = 5) -> list[RankedPassage]:
        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer")
        if not self.avg_len:
            return []
        terms = set(tokenize(question))
        n = len(self.documents)
        ranked = []
        for evidence_id, counts in self.documents.items():
            length = sum(counts.values())
            norm = self.k1 * (1 - self.b + self.b * length / self.avg_len)
            score = 0.0
            for term in sorted(terms):
                tf = counts.get(term, 0)
                if tf:
                    df = self.df[term]
                    idf = log(1 + (n - df + 0.5) / (df + 0.5))
                    score += idf * tf * (self.k1 + 1) / (tf + norm)
            if score:
                ranked.append(RankedPassage(evidence_id, score))
        return sorted(ranked, key=lambda row: (-row.score, row.evidence_id))[:limit]
