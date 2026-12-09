# kipimo on Kaggle Benchmarks

Public task: [gmahia/kipimo-swahili-agent-tasks](https://www.kaggle.com/benchmarks/tasks/gmahia/kipimo-swahili-agent-tasks) (published 2026-12-09).

- `build_task.py` writes `kipimo_task.py` from the packaged data, so the Kaggle task always shows models exactly what `kipimo tasks --blind` shows: input plus label set (server catalog or sector vocabulary). The data file is attached as the Kaggle dataset `gmahia/kipimo-swahili-agent-tasks`.
- The task returns the **strict** kipimo score (0 to 1) and prints per-type and lenient scores in its log.

To update: `python kaggle/build_task.py > kaggle/kipimo_task.py`, then `kaggle b t push kipimo-swahili-agent-tasks -f kaggle/kipimo_task.py -d gmahia/kipimo-swahili-agent-tasks --wait`.

## First runs (2026-12-09, Kaggle model proxy, one run per model)

Every run was rescored offline with `kipimo.score_one` from the downloaded conversation logs; all six match Kaggle's score exactly. Raw summary: `results-2026-12-09.json`.

| Model | Strict | Lenient | server_routing | term_grounding | cascade_routing |
|---|---|---|---|---|---|
| gpt-5.4-mini | 0.785 | 0.851 | 0.92 | 0.643 | 0.589 |
| gemini-3.8-flash | 0.755 | 0.820 | 0.88 | 0.643 | 0.533 |
| claude-haiku-5-5 | 0.743 | 0.808 | 0.80 | 0.714 | 0.596 |
| gemma-4-31b-it (open weights) | 0.659 | 0.724 | 0.76 | 0.571 | 0.471 |
| gpt-oss-120b (open weights) | 0.619 | 0.684 | 0.68 | 0.571 | 0.495 |
| gemini-3-flash-preview | 0.552 | 0.595 | 0.52 | 0.571 | 0.626 |

**Read with care.**
- One run each, and runs vary: gemini-3-flash-preview scored 0.594 in a local run of the same task the same day and 0.552 on Kaggle.
- Differences of a few points between models are not meaningful at n=46.
- No-model floor on routing: 11/25 (0.44), from `kipimo baseline lexical`.
- These are routing-competence scores on a seed set pending native-speaker review, not Swahili fluency scores.
