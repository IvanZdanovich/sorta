# Sorting accuracy

Measures how often the real model puts a file in the right group with the right date. The number to watch is
**wrong at high confidence**, because `sorta organize` files those items without review.

```sh
PYTHONPATH=src python3 evals/run.py --quick          # about a minute
PYTHONPATH=src python3 evals/run.py                  # everything, about five minutes
PYTHONPATH=src python3 evals/run.py --only messy     # one language, risk or group
```

Needs Ollama with the model; the photo cases need macOS. `--json FILE` keeps the results, to compare two runs.
Set `SORTA_MODEL` to compare models. Run the full set after changing the prompt, a group description or the model.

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

Read these with care. The texts are invented and shorter than real files, and the second run is not independent, because
the descriptions were reworded after seeing the first. Even at 0 of 75, the true rate could be up to about 4%.
