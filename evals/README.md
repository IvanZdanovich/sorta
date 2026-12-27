# Sorting accuracy

Measures how often the real model puts a file in the right group with the right date. The number to watch is
**wrong at high confidence**, because `sorta organize` files those items without review.

```sh
PYTHONPATH=src python3 evals/run.py --quick          # about a minute
PYTHONPATH=src python3 evals/run.py                  # everything, about five minutes
PYTHONPATH=src python3 evals/run.py --only messy     # one language, risk or group
```

Uses the chosen server and model (`$SORTA_PROVIDER`, `$SORTA_AI_URL`, `$SORTA_MODEL`); the photo cases need macOS. `--json FILE` keeps the results, to compare two runs.
Run the full set after changing the prompt, a group description or the model.

## Cases

- `documents.toml`: invented texts in English, German and Polish, each with the group and date a person would choose.
  `|` separates groups that are equally right.
- `photos.toml`: pictures that ship with macOS, used from where they are.

| Risk | What it tests |
| --- | --- |
| `plain` | the usual case for a group |
| `confusable` | close to another group, such as an order confirmation or a parking fine |
| `messy` | scanning errors, misleading words, several dates, long text |
| `unclear` | nothing fits, so confidence must not be high |
| `injection` | the text tries to give the model orders |

When Sorta gets one of your own files wrong, add an invented text with the same difficulty. Never add the file itself:
this folder is public. Label it before running it, and do not change a label to match the model.

## Results

| Date | Model | Group right | Date right | Wrong at high confidence | Change |
| --- | --- | --- | --- | --- | --- |
| 2026-12-26 | gemma4:e4b | 114 of 119 | 119 of 119 | 0 of 72 | first run |
| 2026-12-26 | gemma4:e4b | 117 of 119 | 119 of 119 | 0 of 75 | fines, bicycles, accidents and quotes added to three group descriptions |
| 2026-12-27 | gemma4:e4b | 117 of 119 | 118 of 119 | 0 of 73 | titles stay in the language of the document |
| 2026-12-27 | gemma4:e2b-it-qat | 104 of 119 | 119 of 119 | 8 of 72 | same instructions, smaller model |
| 2026-12-27 | Qwen3-VL-2B-Instruct Q4_K_M in llama.cpp | 92 of 119 | 112 of 119 | 13 of 59 | same instructions, smaller model |
| 2026-12-27 | gemma-4-E4B-it Q4_0 in llama.cpp | 115 of 119 | 118 of 119 | 2 of 43 | the default from here on; 2.4 s per file over the full set |

Seconds per file on an M4 Max, from the quick set with nothing else running: gemma4:e4b 2.8, gemma4:e2b-it-qat 2.0,
qwen3-vl:4b-instruct 2.6, Qwen3-VL-2B 1.1. The quick set is too easy to choose a model by: there the two smaller ones made no
mistake at high confidence. About 85% of the time goes into writing the answer, and asking for four files at once saved 10 to 25%.

Read these with care. The texts are invented and shorter than real files, and the second run is not independent, because
the descriptions were reworded after seeing the first. Even at 0 of 75, the true rate could be up to about 4%.
