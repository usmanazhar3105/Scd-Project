import hashlib
import logging
import math
import uuid
from collections import Counter

import numpy as np
from sklearn.cluster import KMeans
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.config import settings
from src.models import Card, Niche
from src.schemas import ClusterItem, ClusterResponse

logger = logging.getLogger("analyst_clusterer")


def _fallback_embedding(text: str, dim: int = 1536) -> list[float]:
    """Deterministic normalized pseudo-embedding if chunk embeddings are absent."""
    vec = [0.0] * dim
    for word in text.lower().split():
        h = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
        idx = h % dim
        vec[idx] += 1.0
    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


async def cluster_cards_by_niche(
    db: AsyncSession,
    k: int | None = None,
) -> ClusterResponse:
    """
    Takes all cards from KB, clusters by niche using k-means on embeddings (k=20),
    names each cluster with the most common niche_tags, and stores to niches table.
    """
    target_k = k or settings.KMEANS_CLUSTERS

    # Load all cards with their chunks to obtain embeddings
    query = select(Card).options(selectinload(Card.chunks))
    result = await db.execute(query)
    cards = result.scalars().all()

    total_cards = len(cards)
    if total_cards == 0:
        return ClusterResponse(
            status="no_cards_found",
            total_cards=0,
            total_clusters=0,
            clusters=[],
        )

    # Extract vectors per card
    card_embeddings: list[list[float]] = []
    valid_cards: list[Card] = []

    for card in cards:
        if card.chunks and len(card.chunks) > 0 and card.chunks[0].embedding:
            emb = card.chunks[0].embedding
            # In sqlite test runs, vector may be string or list
            if isinstance(emb, str):
                import json
                try:
                    emb = json.loads(emb)
                except Exception:
                    emb = _fallback_embedding(card.text)
            card_embeddings.append(list(emb))
        else:
            card_embeddings.append(_fallback_embedding(card.text or card.name))
        valid_cards.append(card)

    matrix = np.array(card_embeddings, dtype=np.float32)

    # Determine effective number of clusters
    actual_k = min(target_k, total_cards)
    if actual_k <= 1:
        labels = np.zeros(total_cards, dtype=int)
    else:
        kmeans = KMeans(n_clusters=actual_k, random_state=42, n_init="auto")
        labels = kmeans.fit_predict(matrix)

    # Group cards by cluster label
    clusters_map: dict[int, list[Card]] = {i: [] for i in range(actual_k)}
    for card, label in zip(valid_cards, labels, strict=False):
        clusters_map[int(label)].append(card)

    # Clear previous niches in DB
    await db.execute(delete(Niche))

    cluster_items: list[ClusterItem] = []

    for cluster_idx, cluster_cards in clusters_map.items():
        if not cluster_cards:
            continue

        # Collect niche tags and determine most common tags
        all_tags: list[str] = []
        for c in cluster_cards:
            if c.niche_tags:
                all_tags.extend(c.niche_tags)

        tag_counts = Counter(t.strip().lower() for t in all_tags if t.strip())
        top_tags = [t for t, _ in tag_counts.most_common(5)]

        if top_tags:
            # Cluster named with top 1-2 most common tags
            if len(top_tags) > 1 and tag_counts[top_tags[1]] >= max(1, tag_counts[top_tags[0]] // 2):
                cluster_name = f"{top_tags[0].title()} & {top_tags[1].title()}"
            else:
                cluster_name = top_tags[0].title()
        else:
            # Fallback name from titles or cluster index
            cluster_name = f"Niche Cluster {cluster_idx + 1}"

        card_ids = [str(c.id) for c in cluster_cards]

        niche_model = Niche(
            id=uuid.uuid4(),
            name=cluster_name,
            cluster_id=cluster_idx,
            tags=top_tags,
            card_count=len(cluster_cards),
            card_ids=card_ids,
            trend_slope=0.0,
            status="flat",
            monthly_breakdown={},
            complaint_count=0,
        )
        db.add(niche_model)
        await db.flush()

        cluster_items.append(
            ClusterItem(
                id=niche_model.id,
                cluster_id=cluster_idx,
                name=cluster_name,
                tags=top_tags,
                card_count=len(cluster_cards),
                card_ids=card_ids,
            )
        )

    await db.commit()

    return ClusterResponse(
        status="success",
        total_cards=total_cards,
        total_clusters=len(cluster_items),
        clusters=cluster_items,
    )
