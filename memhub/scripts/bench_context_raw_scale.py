"""Compare source-authorized FTS and exact object lookup on synthetic SQLite data."""

import math
import sqlite3
import statistics
import time
from contextlib import closing

SCHEMA = """
CREATE TABLE evidence(id TEXT PRIMARY KEY, source_id TEXT, body TEXT);
"""
GRANT_SCHEMA = """
CREATE TABLE grants(source_id TEXT PRIMARY KEY);
INSERT INTO grants VALUES ('public');
"""
SEARCH_SCHEMA = """
CREATE VIRTUAL TABLE evidence_search USING fts5(body, content='evidence');
"""
SEARCH = """
SELECT e.id FROM evidence_search JOIN evidence e ON e.rowid=evidence_search.rowid
JOIN grants USING(source_id) WHERE evidence_search MATCH 'needle'
"""
OBJECT = "SELECT id FROM evidence JOIN grants USING(source_id) WHERE id='e-0000000'"


def fill(db, start, stop):
    with db:
        db.executemany(
            "INSERT INTO evidence VALUES (?,?,?)",
            (
                (
                    f"e-{i:07d}",
                    "private" if i % 2 else "public",
                    "needle" if i < 2 else "other",
                )
                for i in range(start, stop)
            ),
        )
        db.execute("INSERT INTO evidence_search(evidence_search) VALUES('rebuild')")


def plan(db):
    return [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + SEARCH)]


def object_plan(db):
    return [row[3] for row in db.execute("EXPLAIN QUERY PLAN " + OBJECT)]


def _measure(path, sql, repeat):
    if repeat < 1:
        raise ValueError("repeat must be positive")
    times = []
    with closing(sqlite3.connect(path)) as db:
        for _ in range(repeat):
            start = time.perf_counter()
            rows = db.execute(sql).fetchall()
            times.append((time.perf_counter() - start) * 1000)
            if rows != [("e-0000000",)]:
                raise ValueError("expected exactly one authorized match")
    return {
        "target_evidence_id": rows[0][0],
        "p50_ms": statistics.median(times),
        "p95_ms": sorted(times)[math.ceil(repeat * 0.95) - 1],
    }


def measure(path, repeat):
    return _measure(path, SEARCH, repeat)


def measure_object(path, repeat):
    return _measure(path, OBJECT, repeat)
