"""Measure how a source-scoped index changes SQLite retrieval cost."""

import statistics
import time

FILTERED_SQL = """
SELECT event_seq FROM retrieval_documents
WHERE generation_id=? AND state='ready' AND source_id=?
ORDER BY event_seq
"""


def create_schema(db):
    db.executescript("""
        CREATE TABLE retrieval_documents(
            generation_id TEXT, state TEXT, source_id TEXT, event_seq INTEGER PRIMARY KEY
        );
        CREATE INDEX generation_jobs ON retrieval_documents(generation_id,state,event_seq);
    """)


def fill_to(db, start, stop):
    with db:
        db.executemany(
            "INSERT INTO retrieval_documents VALUES ('g','ready',?,?)",
            (("allowed" if i % 100 == 0 else "other", i) for i in range(start, stop)),
        )


def measure(db, sql, params, repeat):
    if repeat < 1:
        raise ValueError("repeat must be positive")
    plan = [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + sql, params)]
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        rows = db.execute(sql, params).fetchall()
        times.append((time.perf_counter() - start) * 1000)
    return {"rows": len(rows), "plan": plan, "p50_ms": statistics.median(times)}
