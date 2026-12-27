# Sorta

Reviews, sorts, tags and searches your documents, photos and videos with AI that runs on your own computer.
File contents are only sent to a model server on your own computer, llama.cpp by default.

## Setup

Needs Python 3.11+ and [llama.cpp](https://github.com/ggml-org/llama.cpp). On macOS also the Xcode command line tools:

```sh
brew install llama.cpp                # on Linux, see the llama.cpp page
git clone --branch v0.2.0 https://github.com/IvanZdanovich/sorta.git && cd sorta
uv tool install .
sorta ai --download                   # the model, Gemma 4 E4B, 5.2 GB
sorta doctor
```

Sorta starts the model when it is needed and stops it when Sorta ends. After ten idle minutes the model leaves the memory.
Coming from 0.1.0 and Ollama? `sorta ai --provider ollama` keeps using it.

Run the other install commands on this page in that folder too. The package called `sorta` on PyPI is a different project.

On Linux, pictures and PDFs need the `media` extra, videos need ffmpeg, and OCR needs Tesseract with your languages:

```sh
sudo apt install ffmpeg tesseract-ocr tesseract-ocr-deu
uv tool install ".[media]"
sorta doctor                         # shows what is missing
```

## Use

Run `sorta review`. Under **Start**, choose a folder with photos and documents and one or more tasks for the same run:

- **Sort into folders**: file copies or the originals into your library.
- **Rename files**: give the files clear names where they are.
- **Find duplicates and bad files**: set them aside for checking.
- **Tag for search**: only describe and tag, so that you can search.

Each task has **Settings**: how names are built, what the folders stand for (group, year, month, type, person or place), your own
groups, and which bad files to look for. They are remembered for the next run.

When the folder is read, each task has its own list of proposals. Click a file to see its picture, text and tags, change its
name or group in the list, and untick what should stay as it is. Nothing is moved or renamed until you confirm, and
**Undo last** reverses it. The page opens at Start when no items are waiting for review.

In the terminal, in one go, for a folder you want sorted:

```sh
sorta organize ~/Downloads           # analyze, show the plan, ask, then file copies
```

It files only what the AI is highly confident about and says how many items need a look. `--all` includes the less
certain ones but never flagged files, `--dry-run` stops after the plan, `--yes` skips the question and `--move` moves the
originals. Only items from the folders you name are filed.

Step by step, with a review in between:

```sh
sorta import ~/Downloads ~/Desktop   # find, analyze and tag (sources are only read)
sorta review                         # check, edit, approve and file in the browser
sorta search "electricity year:2024 type:invoice"
```

Without the browser: `sorta approve` (only high-confidence items, or `--all`), `sorta apply --dry-run`,
`sorta apply`. An interrupted import continues where it stopped with `sorta analyze`.

- `apply` **copies** by default. On APFS the copies take no extra space. `apply --move` moves the originals.
- `sorta undo` reverses the latest filing, setting aside, group move or rename, and says what it did. Repeat it to go
  further back. **Undo last** in the review page reverses only the operation you saw there, so a double click undoes one.
- `sorta dupes` lists identical files. Files are compared by content, so equal names never make a duplicate and different
  names never hide one. **Find duplicates and bad files** also points out different files with the same name, such as
  `report.pdf` and `report (1).pdf`, and says how much of their text is the same.

In the review page, a search covers the selected queue and says when other items match. The address keeps the queue, search
and order, so a reload brings them back. The page asks before it drops edits you have not saved.

## Your files are never deleted

Sorta has no delete function. Files are renamed into place and never replace another file. Each move is recorded
before it happens, so an interrupted one can still be undone. The single exception is a move to another disk:
the original goes only after its copy is flushed and both sides are hashed again.
This is not a backup: keep Time Machine or similar for disk failure and for what you delete yourself.

Files that need a look are flagged during analysis. **Set aside** in the review page, or `sorta triage`, moves them:

```
~/Sorta/_To Verify/
  Duplicates/        identical copies; one is proven to remain before any is moved
  Similar Photos/    smaller or re-saved versions of a photo you also have
  Damaged/           empty, cut short or unreadable
  Low Quality/       very blurry, dark, washed out or tiny photos
  Undone Copies/     library copies from an undone filing
  What was moved.csv where each file came from and why
```

Look through the folders and delete what you do not want in Finder. `sorta triage --dry-run` shows the list first,
**This one is fine** keeps a file where it is, and **Put back** returns one that was moved.
Approving in bulk skips flagged files.

## File names

Files are named by pattern when they are filed, so they sort well in Finder:

| | Default pattern | Examples |
| --- | --- | --- |
| Photos, videos | `{yyyy}_{mm}_{who}_{title\|event\|place\|unique}_{shot\|type}` | `2025_07_Anna_Cake_in_the_garden_portrait`, `2025_07_4821_portrait` |
| Documents | `{yyyy}_{mm}_{title\|org\|unique}_{type}` | `2024_03_Umowa_najmu_mieszkania_contract` |

Titles of documents stay in the language of the document, and what a file is comes last. `{a|b}` uses the first part that is
known. `{unique}` is the number from the old name (`4821` from `IMG_4821`), or a short code. If two names would be equal, the
code goes in front of the type: `2024_03_Umowa_najmu_3fa2b1_contract`. Change the patterns in the settings of a task, under
**File names**, or with `sorta names --media "{yyyy}_{mm}_{dd}_{event}_{who}_{type}"`.
`sorta names` lists all parts.

`sorta rename --dry-run` shows filed items that do not follow the pattern, for example after changing it or naming more
faces; `sorta rename` renames them and `sorta undo` restores the old names. Originals outside the library keep their names
unless you choose **Rename files** under Start. The original name stays searchable.

Portrait, duo and group come from counting faces: one, two, or more people. Correct a name through its tags,
such as `type:group`, `event:wedding` or `person:anna`, then rename.

## Groups you describe

The AI sorts by a plain-language description of each group. Under **Groups** in the review page you can add your own
or reword the built-in ones:

```sh
sorta groups add "Rental Flat" "Papers about the flat at 5 Hill Road: lease, rent, deposit, repairs"
sorta resort --group "Rental Flat"   # check items you already sorted; only makes suggestions
sorta resort --accept                # or accept and decline one by one under Groups
```

Accepted items that are already filed move to the new folder, and `sorta undo` moves them back. A declined suggestion
does not return. `sorta resort` without `--group` checks everything against all groups, for example after rewording one.
Specific descriptions work best: say what belongs, with names, places or topics. Use `--media` for photo and video groups.
You can also change the group of a single filed item in its details.

## Family members (optional)

```sh
uv tool install ".[faces]" --force
sorta faces setup                    # downloads two small models (39 MB), then finds faces
sorta review                         # open People
```

**Examples.** Sorta groups similar faces from your own photos; type a name once per group. Five to ten varied
faces per person work best (light, angle, glasses, age). For children add examples from different ages.

**Mistakes teach it too.** "Is this right?" shows the least certain matches first. A No becomes a counter-example,
which is what separates siblings and other look-alikes.

**Single faces.** Every photo lists its faces: give one a name to add it to that person's examples. If a face was missed,
click **Mark a face that was missed** and draw a box around the head. Boxes without a clear face are refused, because
they would spoil the examples. Under People you can open a person's examples and take out poor ones.

You can also use folders, then run `sorta faces learn`. Each picture must show exactly one face:

```
~/Sorta/People/Anna/        photos of Anna
~/Sorta/People/Anna/not/    people often mistaken for Anna
```

Names become `person:` tags. Faces are stored only in the library's `.sorta` folder.
`sorta faces forget Anna` removes what was learned about one person, `--everyone` removes all face data. Both also work
after the `faces` extra has been uninstalled.

## Library

There is one level of folders. Everything else is in the file name, the tags and the search index.

```
~/Sorta/
  Finance - Invoices/2024_03_City_Power_March_invoice.pdf
  Travel/2025_07_Anna_Ben_At_the_lake_duo.heic
  Work/2024-02-01 Weather Station/     a folder kept whole
  _To Review/                          filed, but the AI could not tell what it is
  _To Verify/                          set aside: damaged, poor or duplicate
  .sorta/                              catalogue, search index and previews
```

`sorta layout year` makes one folder per year instead (`2024/2024_03_City_Power_March_invoice.pdf`), `sorta layout category`
goes back, and `month`, `type`, `person` and `place` work the same way. `sorta layout` shows the current choice. It applies to what you file from then on; filed items stay
where they are.

Give an item in `_To Review` a group in its details and it moves to that folder. A photo of a receipt or letter goes to
the document group and is dated by what is written on it. Use another library with `--library` or `$SORTA_LIBRARY`.

## Folders that belong together

Some folders only make sense whole. Sorta treats a subfolder as one item, and copies or moves it with everything in it, if it

- contains a project file such as `.git`, `package.json`, `pyproject.toml` or `Makefile`,
- mixes files Sorta can read with files it cannot, such as an invoice next to a `.psd`, or
- contains an empty file named `.sorta-keep`, which you can add yourself.

**Split into files** in the review page takes such an item apart. `--no-auto-folders` turns the detection off for a scan,
and `--folders` keeps every direct subfolder whole. Folders do not get Finder tags.

## Tags and search

Tags have a facet: `type`, `event`, `topic`, `org`, `person`, `place`, `year`. On macOS they are also written as Finder tags on
filed files, so Finder can use them. Search covers titles, tags, summaries, synonyms and text inside files.

| Query | Finds |
| --- | --- |
| `beach sunset` | both words (either word if nothing has both) |
| `"exact phrase"` | the phrase |
| `org:acme* year:2024` | tags by facet, `*` as wildcard; `tag:x` for any facet |
| `kind:photo category:travel ext:heic status:applied` | file properties |
| `issue:any` | flagged files; also `damaged`, `low-quality`, `similar` |
| `after:2024-01 before:2024-06` | date range, June included |
| `-topic:work` | everything except |

`sorta search` shows the first 50; `--limit 200` shows more.

## How it decides

1. Apple Vision, PDFKit and AVFoundation extract text (with OCR), scene labels, dates and four video frames.
   On Linux, Pillow, PDFium, Tesseract and ffmpeg do this, without scene labels.
2. A local vision model writes the title, summary, group and tags.
3. Plain code checks the answer: names must occur in the content, dates must be plausible, and clear types
   such as invoice or receipt set the folder. Items that needed correction, or have only a file date, are never "high" confidence.


### Choose the program and the model

Under **Start**, open **AI model** and choose the program, its address and one of the models it offers. In the terminal:

```sh
sorta ai                                            # what is used, and what else is installed
sorta ai --model Qwen/Qwen3-VL-2B-Instruct-GGUF:Q4_K_M --download    # another llama.cpp model from Hugging Face
sorta ai --provider ollama                          # Ollama, with gemma4:e4b unless you choose another
sorta ai --provider llama.cpp --url http://127.0.0.1:8080    # a llama-server that you start yourself
sorta ai --provider llama.cpp --url "" --model ""   # back to the default
```

Ollama, llama.cpp, LM Studio (`lmstudio`) and other OpenAI-compatible servers (`openai`) work; only the first two have been tested.
Only addresses on this computer can be saved. `$SORTA_PROVIDER`, `$SORTA_AI_URL` and `$SORTA_MODEL` go before the saved choice.
Older settings with only `$SORTA_OLLAMA_URL`, or a model such as `gemma4:e4b`, still use Ollama.
Pick a model that sees pictures. The accuracy and speed of some models are in [evals](evals/README.md).

## Limits

On Linux people are not counted, so photos get no portrait, duo or group; old `.doc` and `.rtf` files are filed by name
and date only; and there are no Finder tags.

Speech in videos is not transcribed, and GPS positions are stored but not turned into
place names. Files that exist only in iCloud are skipped, as is anything inside a Photos library.
AVI, MKV and WebM may not decode; they are then catalogued by name and date.
Quality checks are careful guesses: light blur and motion blur in one direction pass, and fog or night shots may be flagged.

## Tests

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
SORTA_LIVE_EVAL=1 PYTHONPATH=src python3 -m unittest tests.test_live tests.test_evals   # Mac with the default model, under a minute
```

The review page is tested in a real browser, which also scans it for accessibility problems. This needs the `dev` extra:

```sh
uv run --no-project --with '.[dev]' playwright install chromium   # once
PYTHONPATH=src uv run --no-project --with '.[dev]' python -m unittest tests.test_review_page
```

The live test makes invented documents, photos and a video, sorts them with the real model, checks the Finder tags as
macOS reads them, and undoes everything. Run it after changing the prompt, the model or the Swift helper.

How often the model sorts correctly is measured in [evals](evals/README.md).
What comes next is in [docs/roadmap.md](docs/roadmap.md).

## Support

If Sorta helps you, you can [buy me a coffee](https://buymeacoffee.com/IvanZdanovich).

## License

[MIT](LICENSE)
