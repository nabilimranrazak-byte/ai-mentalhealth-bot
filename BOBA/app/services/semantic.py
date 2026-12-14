"""Bounded local embedding cache. Only caller-approved messages enter here."""

import asyncio
import hashlib
import math
import threading
from collections import OrderedDict
from urllib.parse import urlsplit

import httpx
from ..settings import settings

MODEL = "all-minilm:latest"
MIN_SIMILARITY = 0.46
_cache = OrderedDict()
_lock = threading.Lock()
_revision = 0


def purge(uid):
    """Drop the user's vectors, including any pending writes from earlier requests."""
    global _revision
    with _lock:
        _revision += 1
        for key in list(_cache):
            if key[0] == uid:
                del _cache[key]


def normalize(row):
    if not isinstance(row, list) or len(row) != 384:
        raise ValueError("Unexpected embedding shape")
    norm = math.hypot(*row)
    if not math.isfinite(norm) or not norm:
        raise ValueError("Invalid embedding")
    return tuple(x / norm for x in row)


async def embed(client, texts):
    response = await client.post(
        "/api/embed",
        json={"model": MODEL, "input": texts, "options": {"num_gpu": 0}},
    )
    response.raise_for_status()
    rows = response.json()["embeddings"]
    if not isinstance(rows, list) or len(rows) != len(texts):
        raise ValueError("Partial batch")
    return [normalize(row) for row in rows]


async def compare(uid, prompt, candidates):
    # Only an explicitly local Ollama server can receive cross-chat excerpts.
    base = settings.ollama_base_url
    if urlsplit(base).hostname not in {"localhost", "127.0.0.1", "::1"}:
        return {}
    keys = [
        (uid, mid, hashlib.sha256(text.encode()).digest()) for mid, text in candidates
    ]
    with _lock:
        revision = _revision
        vectors = {key: _cache[key] for key in keys if key in _cache}
    missing = [(k, t) for k, (_, t) in zip(keys, candidates) if k not in vectors]
    async with httpx.AsyncClient(base_url=base, trust_env=False, timeout=12) as client:
        query = (await embed(client, [prompt[:600]]))[0]
        for start in range(0, len(missing), 32):
            batch = missing[start : start + 32]
            values = await embed(client, [text for _, text in batch])
            with _lock:
                if revision != _revision:
                    return {}
                for (key, _), vector in zip(batch, values):
                    vectors[key] = _cache[key] = vector
                while len(_cache) > 2048:
                    _cache.popitem(last=False)
    if revision != _revision:
        return {}
    return {key[1]: sum(a * b for a, b in zip(query, vectors[key])) for key in keys}


async def scores(uid, prompt, candidates):
    try:
        return await asyncio.wait_for(compare(uid, prompt, candidates), timeout=15)
    except (
        httpx.HTTPError,
        asyncio.TimeoutError,
        TypeError,
        KeyError,
        ValueError,
        OverflowError,
    ):
        # A missing model, timeout or invalid response must not break keyword recall.
        return {}
