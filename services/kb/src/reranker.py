import logging
import re
from typing import Any

from src.config import settings

logger = logging.getLogger("kb_reranker")


class Reranker:
    def __init__(self) -> None:
        self.model: Any = None
        self._initialized = False

    def _init_model(self) -> None:
        if self._initialized:
            return
        try:
            from sentence_transformers import CrossEncoder
            self.model = CrossEncoder(settings.CROSS_ENCODER_MODEL)
            logger.info(f"Loaded CrossEncoder model: {settings.CROSS_ENCODER_MODEL}")
        except Exception as exc:
            logger.warning(
                f"CrossEncoder '{settings.CROSS_ENCODER_MODEL}' unavailable ({exc}). Using lexical-semantic cross-scorer."
            )
            self.model = None
        self._initialized = True

    def rerank(self, query: str, candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """
        Rerank top candidates using sentence-transformers cross-encoder/ms-marco-MiniLM-L-6-v2.
        Falls back to lexical-semantic cross scoring if model/torch is not available.
        """
        if not candidates:
            return []

        self._init_model()

        # Extract text pairs (query, quote/content)
        pairs = [[query, c.get("quote") or c.get("text", "")] for c in candidates]

        if self.model is not None:
            try:
                scores = self.model.predict(pairs)
                for c, s in zip(candidates, scores, strict=False):
                    c["rerank_score"] = float(s)
                return sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)
            except Exception as e:
                logger.warning(f"Error during CrossEncoder prediction: {e}")

        # Lexical-semantic cross-scoring fallback (BM25 term overlap + exact match boost)
        query_words = set(re.findall(r"\w+", query.lower()))
        for c in candidates:
            text = (c.get("quote") or c.get("text") or "").lower()
            text_words = re.findall(r"\w+", text)
            word_set = set(text_words)

            if not query_words or not text_words:
                c["rerank_score"] = c.get("score", 0.0)
                continue

            # Overlap fraction
            overlap = len(query_words.intersection(word_set)) / len(query_words)
            # Density / frequency boost
            term_freq = sum(text.count(w) for w in query_words) / max(1, len(text_words))
            # Exact phrase match boost
            phrase_boost = 0.5 if query.lower() in text else 0.0

            lexical_score = round(overlap * 0.5 + term_freq * 0.3 + phrase_boost * 0.2, 4)
            # Combine with initial hybrid score
            initial_score = c.get("score", 0.5)
            c["rerank_score"] = round(initial_score * 0.4 + lexical_score * 0.6, 4)

        return sorted(candidates, key=lambda x: x["rerank_score"], reverse=True)


reranker = Reranker()
