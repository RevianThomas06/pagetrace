"""Deterministic retrieval evaluation; intentionally independent of model providers.

Relevance is binary, expressed as immutable evidence identifiers. Duplicate
results consume ranking positions but never earn repeated credit.
"""
from dataclasses import dataclass
from math import log2
from collections.abc import Iterable, Sequence


@dataclass(frozen=True)
class RetrievalScores:
    recall: float
    reciprocal_rank: float
    ndcg: float
    precision: float


def score_retrieval(
    ranked_ids: Sequence[str], relevant_ids: Iterable[str], k: int = 5
) -> RetrievalScores:
    """Score one answerable query against explicitly labeled relevant sources."""
    if isinstance(k, bool) or not isinstance(k, int) or k < 1:
        raise ValueError("k must be a positive integer")
    relevant = set(relevant_ids)
    if not relevant:
        raise ValueError("Unanswerable queries require separate abstention evaluation")
    seen: set[str] = set()
    hits: list[int] = []
    for position, source in enumerate(ranked_ids[:k], start=1):
        if source in relevant and source not in seen:
            hits.append(position)
        seen.add(source)
    ideal = sum(1 / log2(i + 1) for i in range(1, min(k, len(relevant)) + 1))
    return RetrievalScores(
        recall=len(hits) / len(relevant),
        reciprocal_rank=1 / hits[0] if hits else 0.0,
        ndcg=sum(1 / log2(i + 1) for i in hits) / ideal,
        precision=len(hits) / k,
    )


def macro_average(scores: Sequence[RetrievalScores]) -> RetrievalScores:
    if not scores:
        raise ValueError("At least one answerable query is required")
    return RetrievalScores(*(
        sum(getattr(row, metric) for row in scores) / len(scores)
        for metric in ("recall", "reciprocal_rank", "ndcg", "precision")
    ))
