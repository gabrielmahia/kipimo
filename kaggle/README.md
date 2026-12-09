# kipimo on Kaggle Benchmarks

Public task: [gmahia/kipimo-swahili-agent-tasks](https://www.kaggle.com/benchmarks/tasks/gmahia/kipimo-swahili-agent-tasks) (published 2026-12-09).

- `build_task.py` writes `kipimo_task.py` from the packaged data, so the Kaggle task always shows models exactly what `kipimo tasks --blind` shows: input plus label set (server catalog or sector vocabulary). The data file is attached as the Kaggle dataset `gmahia/kipimo-swahili-agent-tasks`.
- The task returns the **strict** kipimo score (0 to 1) and prints per-type and lenient scores in its log.

To update: `python kaggle/build_task.py > kaggle/kipimo_task.py`, then `kaggle b t push kipimo-swahili-agent-tasks -f kaggle/kipimo_task.py -d gmahia/kipimo-swahili-agent-tasks --wait`.

## Results (2026-12-09, Kaggle model proxy, three runs per model)

Every run was rescored offline with `kipimo.score_one` from the downloaded conversation logs; all match Kaggle's score exactly. Per-run scores and the raw rescoring: `results-2026-12-09.json`. A fourth run (run 2) completed but is not retrievable, because the CLI downloads only each model's latest run; it is excluded, not counted as zero.

| Model | Strict mean | Strict range | Lenient mean | server_routing | term_grounding | cascade_routing |
|---|---|---|---|---|---|---|
| gpt-5.4-mini | 0.758 | 0.733–0.785 | 0.809 | 0.88 | 0.64 | 0.55 |
| gemini-3.8-flash | 0.755 | 0.755–0.755 | 0.820 | 0.88 | 0.64 | 0.53 |
| claude-haiku-5-5 | 0.729 | 0.716–0.743 | 0.780 | 0.77 | 0.71 | 0.60 |
| gemma-4-31b-it (open weights) | 0.664 | 0.648–0.687 | 0.730 | 0.73 | 0.62 | 0.51 |
| gpt-oss-120b (open weights) | 0.660 | 0.619–0.703 | 0.725 | 0.72 | 0.62 | 0.53 |
| gemini-3-flash-preview | 0.564 | 0.545–0.595 | 0.607 | 0.56 | 0.55 | 0.61 |

**Read with care.**
- Three runs show the spread but are not enough to rank close models. The ranges of the top three overlap, and so do the two open-weight models.
- gemini-3.8-flash gave the same score on all three runs; the others varied by up to 8 points.
- The two open-weight models trail the best hosted ones by about 9 points strict, mostly on routing.
- No-model floor on routing: 11/25 (0.44), from `kipimo baseline lexical`.
- These are routing-competence scores on a seed set pending native-speaker review, not Swahili fluency scores.
