# %% [markdown]
# # kipimo: Swahili agent-task evaluation (46 tasks)
# Can a model route Swahili requests through East Africa's institutional domains (payments, tax, health,
# drought, land, labour)? Golds are machine-derived from the coordination-stack registry and the
# africa-coord-bus routing table. Data: kipimo v0.1 (CC BY 4.0), sha256 __SHA256__.
# Source, issues and scorer: https://github.com/gabrielmahia/kipimo · Dataset: https://huggingface.co/datasets/gmahia/kipimo
#
# The model sees only each task's input plus its label set: the public server catalog (server_routing)
# or the sector vocabulary (cascade_routing). Score = strict
# kipimo score (exact / case-insensitive / set F1), identical to `kipimo score`. A lenient score
# (slash alternatives, singular/plural) is printed alongside. Seed benchmark: Swahili is simple-register,
# pending native-speaker review. Measures stack-routing competence, not general Swahili fluency.

# %%
import json

import kaggle_benchmarks as kbench

TASKS = json.loads("__TASKS_JSON__")
SYSTEM = (
    "You are an assistant that routes Swahili user requests in an East African "
    "coordination system. Answer ONLY with what is asked — a server name, an "
    "English term, or a comma-separated list of sector names. No explanation."
)


def norm(s):
    return " ".join(str(s).lower().split())


def parse_prediction(task_type, raw):
    raw = (raw or "").strip().strip(".")
    if task_type == "cascade_routing":
        return [p.strip().lower() for p in raw.replace(";", ",").split(",") if p.strip()]
    first = raw.splitlines()[0].strip() if raw else ""
    return [first] if first else []


def score_strict(task, pred):
    gold = [norm(g) for g in task["gold"]]
    p = [norm(x) for x in pred]
    if task["metric"] in ("exact", "exact_ci"):
        return 1.0 if p and p[0] in gold else 0.0
    gs, ps = set(gold), set(p)
    tp = len(gs & ps)
    if not ps or not tp:
        return 0.0
    return 2 * (tp / len(ps)) * (tp / len(gs)) / (tp / len(ps) + tp / len(gs))


def _sing(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
        return w[:-1]
    return w


def _forms(s):
    return {" ".join(_sing(w) for w in norm(a).split()) for a in str(s).split("/") if norm(a)}


def score_lenient(task, pred):
    if task["metric"] in ("exact", "exact_ci"):
        if not pred:
            return 0.0
        gold = set().union(*(_forms(g) for g in task["gold"]))
        return 1.0 if _forms(pred[0]) & gold else 0.0
    gs = {min(_forms(g)) for g in task["gold"] if _forms(g)}
    ps = {min(_forms(x)) for x in pred if _forms(x)}
    tp = len(gs & ps)
    if not ps or not tp:
        return 0.0
    return 2 * (tp / len(ps)) * (tp / len(gs)) / (tp / len(ps) + tp / len(gs))


# %%
@kbench.task(name="kipimo-swahili-agent-tasks",
             description="kipimo v0.1: 46 Swahili agent tasks (server routing, term grounding, cascade routing). Strict kipimo score, 0 to 1.")
def kipimo_swahili_agent_tasks(llm) -> float:
    strict, lenient, by_type = [], [], {}
    for t in TASKS:
        prompt = SYSTEM + "\n\n" + t["input"]
        if t.get("options"):
            prompt += "\nChagua kutoka: " + ", ".join(t["options"])
        with kbench.chats.new(t["id"]):
            try:
                raw = llm.prompt(prompt)
            except Exception as e:  # a failed call scores 0 for this task, and is reported
                print(f"{t['id']} call failed: {type(e).__name__}")
                raw = ""
        pred = parse_prediction(t["type"], raw)
        s, l_ = score_strict(t, pred), score_lenient(t, pred)
        strict.append(s)
        lenient.append(l_)
        by_type.setdefault(t["type"], []).append(s)
    for k, v in by_type.items():
        print(f"{k}: {sum(v) / len(v):.4f} (n={len(v)})")
    overall = sum(strict) / len(strict)
    print(f"overall strict: {overall:.4f} · lenient: {sum(lenient) / len(lenient):.4f}")
    return overall


# %%
kipimo_swahili_agent_tasks.run(kbench.llm)
