import uuid
from typing import Any

import tiktoken

from src.config import settings

try:
    _tokenizer = tiktoken.get_encoding("cl100k_base")
except Exception:
    _tokenizer = None


def count_tokens(text: str) -> int:
    """Count tokens using cl100k_base or word approximation fallback."""
    if _tokenizer:
        return len(_tokenizer.encode(text))
    return max(1, len(text.split()) * 4 // 3)


def chunk_text(
    card_id: uuid.UUID,
    text: str,
    target_tokens: int = settings.CHUNK_TOKEN_SIZE,
    overlap_tokens: int = settings.CHUNK_TOKEN_OVERLAP,
) -> list[dict[str, Any]]:
    """
    Split text into 300-token chunks with overlap.
    Each chunk retains card_id, chunk_index, and text content.
    """
    if not text.strip():
        return []

    chunks: list[dict[str, Any]] = []

    if _tokenizer:
        tokens = _tokenizer.encode(text)
        total_tokens = len(tokens)
        step = max(1, target_tokens - overlap_tokens)

        chunk_idx = 0
        start = 0
        while start < total_tokens:
            end = min(total_tokens, start + target_tokens)
            chunk_token_slice = tokens[start:end]
            chunk_str = _tokenizer.decode(chunk_token_slice)

            chunks.append(
                {
                    "chunk_id": uuid.uuid4(),
                    "card_id": card_id,
                    "chunk_index": chunk_idx,
                    "text": chunk_str.strip(),
                }
            )
            chunk_idx += 1
            start += step
            if end >= total_tokens:
                break
    else:
        # Fallback: word-based chunker (~225 words ≈ 300 tokens)
        words = text.split()
        target_words = max(10, int(target_tokens * 0.75))
        overlap_words = max(1, int(overlap_tokens * 0.75))
        step_words = max(1, target_words - overlap_words)

        chunk_idx = 0
        start = 0
        while start < len(words):
            end = min(len(words), start + target_words)
            chunk_str = " ".join(words[start:end])

            chunks.append(
                {
                    "chunk_id": uuid.uuid4(),
                    "card_id": card_id,
                    "chunk_index": chunk_idx,
                    "text": chunk_str.strip(),
                }
            )
            chunk_idx += 1
            start += step_words
            if end >= len(words):
                break

    return chunks
