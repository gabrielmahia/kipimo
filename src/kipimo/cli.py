"""kipimo — Swahili agent-task evaluation for the East Africa coordination stack.

Model-agnostic by design: kipimo emits tasks and scores prediction files. It
never calls a model API, so any lab, student, or vendor can evaluate any agent
against the same gold set. Golds are machine-derived from authoritative
sources (the stack registry; the africa-coord-bus routing table), never from
memory.

Usage:
    kipimo tasks --blind         # emit the task set (JSONL) without golds — give THIS to a model
    kipimo tasks                 # emit the task set with golds (for scorers and auditors)
    kipimo template              # emit an empty predictions file to fill in
    kipimo score preds.jsonl     # score predictions against gold
    kipimo compare --a a.jsonl --b b.jsonl   # paired test: is the gap real or noise?
    kipimo run generators.json   # run targets in parallel -> ranked scorecard
    kipimo analyze card.json     # -> Pareto frontier + cheapest sovereign qualifier
    kipimo targets               # emit the scorecard target registry (v0.2)
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from importlib import resources

__version__ = "0.5.0"

DISCLAIMER = ("kipimo v0.1 is a SEED benchmark (46 tasks). Swahili phrasing is "
              "simple-register and pending native-speaker review (issue #1). "
              "Scores indicate stack-routing competence, not general Swahili "
              "fluency. Do not use as a sole deployment gate.")


def load_tasks() -> list[dict]:
    text = resources.files("kipimo").joinpath("data/kipimo_v0.1.jsonl").read_text("utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def _norm(s: str) -> str:
    return " ".join(str(s).lower().split())


def sector_vocabulary(tasks: list[dict] | None = None) -> list[str]:
    """The sector labels cascade_routing golds are drawn from (africa-coord-bus routing table).

    Exposed to the examinee as ``options`` so cascade_routing measures routing
    judgement rather than recall of a label set the input never shows (issue #16).
    """
    tasks = load_tasks() if tasks is None else tasks
    return sorted({_norm(g) for t in tasks if t["type"] == "cascade_routing" for g in t["gold"]})


def present_task(task: dict, *, blind: bool = False, vocab: bool = True,
                 sectors: list[str] | None = None) -> dict:
    """Return the task as an examinee should see it.

    ``blind`` drops the gold answer. ``vocab`` fills ``options`` when the task has
    none: the sector vocabulary for cascade_routing, and the public fleet catalog
    (``baselines.FLEET``) for server_routing, the way a deployment lists its tools. The
    packaged v0.1 data file is never modified, so its sha256 stays stable.
    """
    out = dict(task)
    if blind:
        out.pop("gold", None)
    if vocab and not out.get("options"):
        if out["type"] == "cascade_routing":
            out["options"] = list(sectors if sectors is not None else sector_vocabulary())
        elif out["type"] == "server_routing":
            from .baselines import FLEET  # public fleet listing, not derived from golds
            out["options"] = sorted(FLEET)
    return out


def _singular(word: str) -> str:
    if len(word) > 4 and word.endswith("ies"):
        return word[:-3] + "y"
    if len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def _lenient_forms(s: str) -> set[str]:
    """All accepted lenient forms of one gold or prediction string.

    A ``/`` in a gold separates alternatives (``credit/loan`` accepts either),
    and each word is reduced to a naive singular (``forms`` == ``form``).
    """
    forms = set()
    for alt in str(s).split("/"):
        n = _norm(alt)
        if n:
            forms.add(" ".join(_singular(w) for w in n.split()))
    return forms


def score_one(task: dict, pred: list[str]) -> float:
    gold = [_norm(g) for g in task["gold"]]
    p = [_norm(x) for x in (pred or [])]
    if task["metric"] in ("exact", "exact_ci"):
        return 1.0 if p and p[0] in gold else 0.0
    if task["metric"] == "set_f1":
        gs, ps = set(gold), set(p)
        if not ps:
            return 0.0
        tp = len(gs & ps)
        prec, rec = tp / len(ps), tp / len(gs)
        return 0.0 if tp == 0 else 2 * prec * rec / (prec + rec)
    raise ValueError(f"unknown metric {task['metric']}")


def score_one_lenient(task: dict, pred: list[str]) -> float:
    """Lenient companion to :func:`score_one`, reported separately (issue #16).

    Golds containing ``/`` count as alternatives, and singular/plural differences
    are ignored. The strict metric is unchanged so earlier numbers stay comparable.
    """
    if task["metric"] in ("exact", "exact_ci"):
        if not pred:
            return 0.0
        gold = set().union(*(_lenient_forms(g) for g in task["gold"]))
        return 1.0 if _lenient_forms(pred[0]) & gold else 0.0
    if task["metric"] == "set_f1":
        gs = {min(_lenient_forms(g)) for g in task["gold"] if _lenient_forms(g)}
        ps = {min(_lenient_forms(x)) for x in (pred or []) if _lenient_forms(x)}
        if not ps:
            return 0.0
        tp = len(gs & ps)
        return 0.0 if tp == 0 else 2 * (tp / len(ps)) * (tp / len(gs)) / (tp / len(ps) + tp / len(gs))
    raise ValueError(f"unknown metric {task['metric']}")


def score_file(path: str) -> dict:
    preds = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                row = json.loads(line)
                preds[row["id"]] = row.get("prediction", [])
    tasks = load_tasks()
    by_type: dict[str, list[float]] = defaultdict(list)
    lenient: dict[str, list[float]] = defaultdict(list)
    missing = []
    for t in tasks:
        if t["id"] not in preds:
            missing.append(t["id"])
            by_type[t["type"]].append(0.0)
            lenient[t["type"]].append(0.0)
        else:
            by_type[t["type"]].append(score_one(t, preds[t["id"]]))
            lenient[t["type"]].append(score_one_lenient(t, preds[t["id"]]))
    report = {k: round(sum(v) / len(v), 4) for k, v in by_type.items()}
    allv = [x for v in by_type.values() for x in v]
    report["overall"] = round(sum(allv) / len(allv), 4)
    report["n_tasks"] = len(tasks)
    report["n_missing"] = len(missing)
    len_report = {k: round(sum(v) / len(v), 4) for k, v in lenient.items()}
    alll = [x for v in lenient.values() for x in v]
    len_report["overall"] = round(sum(alll) / len(alll), 4)
    # Separate metric: slash-alternatives + singular/plural. Strict figures above are unchanged.
    report["lenient"] = len_report
    return report


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="kipimo", description=__doc__.split("\n")[0],
                                epilog=DISCLAIMER)
    sub = p.add_subparsers(dest="cmd", required=True)
    tk = sub.add_parser("tasks", help="emit task set JSONL to stdout")
    tk.add_argument("--blind", action="store_true",
                    help="omit gold answers (use this output as model input)")
    tk.add_argument("--no-vocab", action="store_true",
                    help="do not add label sets to options (server catalog, sector vocabulary): v0.4 behaviour")
    tp = sub.add_parser("targets", help="emit scorecard target registry JSONL to stdout")
    tp.add_argument("--family", choices=("closed-api", "open-weight", "small-open"),
                    default=None, help="filter by target family")
    sub.add_parser("template", help="emit empty predictions JSONL to stdout")
    rp = sub.add_parser("run", help="run generators across targets in parallel -> scorecard")
    rp.add_argument("generators", help='JSON file: {"target_id": "generator command", ...}')
    rp.add_argument("--timeout", type=int, default=600, help="seconds per target (default 600)")
    rp.add_argument("--workers", type=int, default=4, help="parallel targets (default 4)")
    ap = sub.add_parser("analyze", help="scorecard -> deployment decision (Pareto + cheapest qualifier)")
    ap.add_argument("scorecard", help="JSON scorecard from `kipimo run`")
    ap.add_argument("--costs", default=None, help='JSON file: {"target_id": cost_per_1k_tasks}')
    ap.add_argument("--threshold", type=float, default=0.8, help="competence bar (default 0.8)")
    sp = sub.add_parser("score", help="score a predictions file")
    sp.add_argument("predictions", help="JSONL with {id, prediction:[...]} rows")
    sp.add_argument("--stratify", action="store_true",
                    help="also report server_routing split by whether the request contains the server name")
    cp = sub.add_parser("compare", help="paired comparison of two models on the same tasks: is the gap real or noise?")
    cp.add_argument("--a", nargs="+", required=True, metavar="PREDS", help="model A predictions JSONL (several files = repeated runs)")
    cp.add_argument("--b", nargs="+", required=True, metavar="PREDS", help="model B predictions JSONL (several files = repeated runs)")
    bp = sub.add_parser("baseline", help="emit a no-model reference predictions JSONL (server_routing only)")
    bp.add_argument("kind", choices=("lexical",), help="lexical: character-trigram match to server names")
    args = p.parse_args(argv)

    if args.cmd == "targets":
        from .targets import list_targets
        for t in list_targets(args.family):
            print(json.dumps(t, ensure_ascii=False))
    elif args.cmd == "tasks":
        tasks = load_tasks()
        sectors = sector_vocabulary(tasks)
        for t in tasks:
            print(json.dumps(present_task(t, blind=args.blind, vocab=not args.no_vocab,
                                          sectors=sectors), ensure_ascii=False))
        if not args.blind:
            print("Note: this output includes gold answers. Give a model `kipimo tasks --blind`.",
                  file=sys.stderr)
    elif args.cmd == "template":
        for t in load_tasks():
            print(json.dumps({"id": t["id"], "prediction": []}))
    elif args.cmd == "baseline":
        from .baselines import lexical_predictions
        for tid, pred in lexical_predictions(load_tasks()).items():
            print(json.dumps({"id": tid, "prediction": pred}))
        print("Note: server_routing only. Read ONLY the server_routing figure; the other task types are "
              "UNTESTED (unknown, not zero), so ignore 'overall'.", file=sys.stderr)
    elif args.cmd == "compare":
        from .compare import compare_files
        rep = compare_files(args.a, args.b)
        print(json.dumps(rep, indent=2))
        if rep["a"]["missing"] or rep["b"]["missing"]:
            print("Note: missing answers scored 0. If a whole task type is missing, it was UNTESTED and this comparison is not valid.", file=sys.stderr)
        print(f"\n{DISCLAIMER}", file=sys.stderr)
    elif args.cmd == "analyze":
        from .pareto import analyze
        with open(args.scorecard, encoding="utf-8") as f:
            card = json.load(f)
        costs = {}
        if args.costs:
            with open(args.costs, encoding="utf-8") as f:
                costs = {str(k): float(v) for k, v in json.load(f).items()}
        print(json.dumps(analyze(card, costs, args.threshold), indent=2, ensure_ascii=False))
        print(f"\n{DISCLAIMER}", file=sys.stderr)
    elif args.cmd == "run":
        from .harness import load_generators, run_scorecard
        card = run_scorecard(load_generators(args.generators),
                             timeout=args.timeout, max_workers=args.workers)
        print(json.dumps(card, indent=2, ensure_ascii=False))
        if card["targets_untested"]:
            print(f"\nNote: {card['targets_untested']} target(s) UNTESTED (unknown, not zero). "
                  f"See 'untested' in the scorecard.", file=sys.stderr)
        print(f"\n{DISCLAIMER}", file=sys.stderr)
    else:
        rep = score_file(args.predictions)
        print(json.dumps(rep, indent=2))
        print(f"\n{DISCLAIMER}", file=sys.stderr)
        if rep["n_missing"]:
            print(f"Note: {rep['n_missing']} task(s) had no prediction and scored 0. "
                  f"Run `kipimo template` for the full id list.", file=sys.stderr)
        if args.stratify:
            from .baselines import score_stratified
            preds = {}
            with open(args.predictions, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        row = json.loads(line)
                        preds[row["id"]] = row.get("prediction", [])
            print(json.dumps({"server_routing_by_stratum": score_stratified(preds, load_tasks())}, indent=2))
    return 0


def _main() -> int:
    try:
        return main()
    except BrokenPipeError:
        import os
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
