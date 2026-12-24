"""Tenant-scoped deterministic document chunking and grounded retrieval helpers."""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass

EMBEDDING_DIM = 384
EMBEDDING_MODEL_NAME = "hash-bow-v1"
SEMANTIC_EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"

_WHITESPACE_RE = re.compile(r"\s+")
_TOKEN_RE = re.compile(r"[a-zA-Z0-9]{2,}")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "that",
        "this",
        "from",
        "are",
        "was",
        "were",
        "has",
        "have",
        "had",
        "into",
        "over",
        "under",
        "about",
        "after",
        "before",
        "will",
        "would",
        "could",
        "should",
        "than",
        "then",
        "they",
        "them",
        "their",
        "there",
        "been",
        "being",
        "not",
        "but",
        "its",
        "our",
        "you",
        "your",
    }
)


@dataclass(frozen=True, slots=True)
class DocumentChunkSpec:
    """Deterministic chunk emitted from a document body."""

    chunk_index: int
    content: str
    token_count: int
    content_hash: str


@dataclass(frozen=True, slots=True)
class RagChunk:
    """Chunk projection used for bounded hybrid retrieval."""

    chunk_id: str
    document_id: str
    document_title: str
    source_ref: str
    content: str
    embedding: tuple[float, ...] | None = None
    chunk_index: int = 0


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """Ranked retrieval result with transparent lexical/vector score breakdown."""

    chunk: RagChunk
    combined_score: float
    lexical_score: float
    vector_score: float


def sanitize_excerpt(text: str, *, max_length: int = 400) -> str:
    """Strip control characters and bound an evidence excerpt for safe display."""
    cleaned = _CONTROL_RE.sub("", text).strip()
    if len(cleaned) <= max_length:
        return cleaned
    return cleaned[: max(1, max_length - 1)].rstrip() + "…"


def chunk_document(
    content: str,
    *,
    max_chars: int = 600,
    overlap: int = 80,
) -> list[DocumentChunkSpec]:
    """Split content into deterministic overlapping character/word windows."""
    if max_chars < 50:
        raise ValueError("max_chars must be at least 50.")
    if overlap < 0 or overlap >= max_chars:
        raise ValueError("overlap must be >= 0 and < max_chars.")
    text = _WHITESPACE_RE.sub(" ", content).strip()
    if not text:
        return []
    step_floor = max(1, overlap)
    step = max(1, max_chars - overlap)
    specs: list[DocumentChunkSpec] = []
    start = 0
    idx = 0
    while start < len(text):
        end = min(len(text), start + max_chars)
        if end < len(text):
            window = text[start:end]
            sentence_cut = max(window.rfind(". "), window.rfind("; "), window.rfind("\n"))
            space_cut = window.rfind(" ")
            cut = sentence_cut if sentence_cut > len(window) // 2 else space_cut
            if cut > len(window) // 3:
                end = start + cut + 1
        piece = text[start:end].strip()
        if piece:
            specs.append(
                DocumentChunkSpec(
                    chunk_index=idx,
                    content=piece,
                    token_count=max(1, len(piece) // 4),
                    content_hash=hashlib.sha256(piece.encode("utf-8")).hexdigest(),
                )
            )
            idx += 1
        if end >= len(text):
            break
        next_start = end - step_floor
        start = max(next_start, start + step)
    return specs


def tokenize(text: str) -> list[str]:
    """Lowercase tokenization with deterministic stopword removal."""
    return [tok for tok in _TOKEN_RE.findall(text.lower()) if tok not in _STOPWORDS]


def hash_embedding(text: str, *, dims: int = EMBEDDING_DIM) -> list[float]:
    """Deterministic signed hashing bag-of-words embedding (NOT a neural model).

    Used for offline, zero-cost vector similarity and pgvector storage. Clearly
    labeled ``hash-bow-v1``; it must not be represented as semantic ML embeddings.
    """
    if dims <= 0:
        raise ValueError("dims must be positive.")
    tokens = _TOKEN_RE.findall(text.lower())
    vec = [0.0] * dims
    if not tokens:
        return vec
    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(digest[:4], "big") % dims
        sign = 1.0 if digest[4] % 2 == 0 else -1.0
        vec[index] += sign
    norm = math.sqrt(sum(v * v for v in vec))
    if norm == 0.0:
        return vec
    return [round(v / norm, 6) for v in vec]


def to_pgvector_literal(vector: Sequence[float]) -> str:
    """Render a float sequence as a pgvector text literal."""
    return "[" + ",".join(f"{float(v):.6f}" for v in vector) + "]"


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))


def lexical_score(query: str, text: str) -> float:
    """Simple deterministic coverage score between query and chunk tokens."""
    q_tokens = set(tokenize(query))
    if not q_tokens:
        return 0.0
    t_tokens = set(tokenize(text))
    if not t_tokens:
        return 0.0
    hits = len(q_tokens & t_tokens)
    return hits / len(q_tokens)


def retrieve_chunks(
    query: str,
    chunks: Sequence[RagChunk],
    *,
    top_k: int = 5,
    min_score: float = 0.05,
    query_embedding: Sequence[float] | None = None,
) -> list[RetrievedChunk]:
    """Rank chunks with hybrid lexical + vector similarity.

    When ``query_embedding`` is omitted a deterministic ``hash-bow-v1`` embedding is
    used for offline/unit compatibility; callers with a semantic backend should pass
    the matching model's query vector explicitly.
    """
    if not chunks:
        return []
    q_lex_tokens = set(tokenize(query))
    resolved_query_embedding: Sequence[float] | None = query_embedding
    if resolved_query_embedding is None and q_lex_tokens:
        resolved_query_embedding = hash_embedding(query)
    ranked: list[RetrievedChunk] = []
    for chunk in chunks:
        c_tokens = set(tokenize(chunk.content))
        lex = (len(q_lex_tokens & c_tokens) / len(q_lex_tokens)) if q_lex_tokens else 0.0
        vec_score = 0.0
        if resolved_query_embedding is not None and chunk.embedding is not None:
            vec_score = max(0.0, cosine_similarity(resolved_query_embedding, chunk.embedding))
        combined = (0.65 * lex) + (0.35 * vec_score)
        if combined < min_score:
            continue
        ranked.append(
            RetrievedChunk(
                chunk=chunk,
                combined_score=round(combined, 4),
                lexical_score=round(lex, 4),
                vector_score=round(vec_score, 4),
            )
        )
    ranked.sort(key=lambda r: (-r.combined_score, r.chunk.chunk_id))
    return ranked[: max(1, top_k)]
