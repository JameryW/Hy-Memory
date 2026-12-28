"""Time filtered retrieval with the production raw vector adapter in a temporary store."""

import math
import time
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

from one_memory.retrieval.vector_store import RawVectorRecord, RawVectorStore

DIMENSIONS = 512


def _layer(size, repeat):
    if size < 1:
        raise ValueError("size must be positive")
    with TemporaryDirectory() as tmp:
        directory = Path(tmp) / "vectors"
        with closing(
            RawVectorStore.create(directory, generation_id="g", dimensions=DIMENSIONS)
        ) as store:
            allowed = [f"c{i}" for i in range(min(64, size))]
            query = (1.0,) + (0.0,) * (DIMENSIONS - 1)
            for start in range(0, size, 256):
                records = []
                for i in range(start, min(start + 256, size)):
                    # Out-of-scope chunks match perfectly so a global top-K would lose recall.
                    vector = list(query)
                    if i < len(allowed):
                        vector[i + 1] = 1.0
                    records.append(
                        RawVectorRecord(f"c{i}", "build", "g", tuple(vector))
                    )
                store.upsert(records)
            counts = []
            times = []
            correct = True
            for _ in range(repeat):
                start = time.monotonic()
                result = store.search(query, allowed, len(allowed), start + 30)
                times.append((time.monotonic() - start) * 1000)
                counts.append(len(result.hits))
                correct &= (
                    result.complete
                    and len(result.hits) == len(allowed)
                    and {hit.chunk_id for hit in result.hits} == set(allowed)
                )
        return {
            "chunks": size,
            "allowlist": len(allowed),
            "correct": correct,
            "returned_counts": counts,
            "p95_ms": sorted(times)[math.ceil(0.95 * repeat) - 1],
            "directory_bytes": sum(
                p.stat().st_size for p in directory.rglob("*") if p.is_file()
            ),
        }


def run(sizes, repeat):
    if repeat < 1:
        raise ValueError("repeat must be positive")
    return {
        "dimensions": DIMENSIONS,
        "results": [_layer(size, repeat) for size in sizes],
    }
