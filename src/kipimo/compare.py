"""kipimo.compare: is model A really better than model B, or is the gap noise?

Two models answer the same tasks, so the right unit is the per-task difference, not two separate averages (Miller 2024, "Adding Error Bars to Evals", arXiv 2411.00640).
Repeated runs of a model are averaged within each task first: three runs of 46 tasks are still 46 tasks, not 138.

The interval is a bootstrap over tasks, resampled within each task type so the mix of types stays fixed. The p-value is a paired sign-flip permutation test. Both are seeded and use
only the standard library. They describe tasks LIKE these 46. They say nothing about Swahili ability in general.
"""
from __future__ import annotations

import json
import random
from collections import defaultdict

from .cli import load_tasks, score_one

RESAMPLES = 10_000
SEED = 20261229


def item_scores(paths: list[str], tasks: list[dict]) -> tuple[dict[str, float], int]:
    """Strict score per task, averaged over runs, and how many answers were missing (a missing answer scores 0, as in ``kipimo score``)."""
    totals: dict[str, float] = defaultdict(float)
    missing = 0
    for path in paths:
        with open(path, encoding="utf-8") as f:
            preds = {r["id"]: r.get("prediction", []) for r in (json.loads(x) for x in f if x.strip())}
        for t in tasks:
            if t["id"] in preds:
                totals[t["id"]] += score_one(t, preds[t["id"]])
            else:
                missing += 1
    return {t["id"]: totals[t["id"]] / len(paths) for t in tasks}, missing


def paired(diffs_by_type: dict[str, list[float]], resamples: int = RESAMPLES, seed: int = SEED) -> dict:
    """Mean difference, 95% interval and p-value from per-task differences grouped by task type."""
    rng = random.Random(seed)
    groups = [g for g in diffs_by_type.values() if g]
    flat = [d for g in groups for d in g]
    n = len(flat)
    mean = sum(flat) / n
    boot = sorted(sum(sum(rng.choices(g, k=len(g))) for g in groups) / n for _ in range(resamples))
    moved = [abs(d) for d in flat if d]   # a zero difference is unchanged by a sign flip
    target = abs(mean) * n - 1e-9
    extreme = sum(abs(sum(m if rng.random() < 0.5 else -m for m in moved)) >= target for _ in range(resamples))
    return {"difference": round(mean, 4), "ci95": [round(boot[int(0.025 * resamples)], 4), round(boot[int(0.975 * resamples) - 1], 4)],
            "p_value": round((extreme + 1) / (resamples + 1), 4), "tasks": n, "tasks_that_differ": len(moved)}


def compare_files(a: list[str], b: list[str], resamples: int = RESAMPLES, seed: int = SEED) -> dict:
    tasks = load_tasks()
    (sa, ma), (sb, mb) = item_scores(a, tasks), item_scores(b, tasks)
    by_type: dict[str, list[float]] = defaultdict(list)
    for t in tasks:
        by_type[t["type"]].append(sa[t["id"]] - sb[t["id"]])
    res = paired(by_type, resamples, seed)
    lo, hi = res["ci95"]
    clear = res["p_value"] < 0.05 and (lo > 0 or hi < 0)   # both must agree
    return {"a": {"runs": len(a), "score": round(sum(sa.values()) / len(tasks), 4), "missing": ma},
            "b": {"runs": len(b), "score": round(sum(sb.values()) / len(tasks), 4), "missing": mb}, **res,
            "by_type_difference": {k: round(sum(v) / len(v), 4) for k, v in by_type.items()},
            "verdict": ("A scores higher" if res["difference"] > 0 else "B scores higher") if clear else "too close to call"}
