# Sorta

Reviews, sorts, tags and searches your documents, photos and videos with AI that runs on your own computer.
File contents are only sent to a model server on your own computer, llama.cpp by default.

## Setup

Needs Python 3.11+ and [llama.cpp](https://github.com/ggml-org/llama.cpp). On macOS also the Xcode command line tools:

```sh
brew install llama.cpp                # on Linux, see the llama.cpp page
git clone --branch v0.5.0 https://github.com/IvanZdanovich/sorta.git && cd sorta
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

**One file type at a time.** When you choose a folder, Start lists its file types, such as PDF, JPG or MP4, with the number of files. This
needs no AI. Untick what should wait for a better time. The AI then reads one type after the other: documents, photos, videos, and last
the folders kept as one item. Once Sorta has timed a few files, it also shows about how long a type takes. You can put off a type while
it is read, too: the current file is finished, and the next type goes on. What waits is listed at the end, and one click reads it.

When the folder is read, each task has its own list of proposals. Click a file to see its picture, text and tags, change its
name or group in the list, and untick what should stay as it is. Nothing is moved or renamed until you confirm, and
**Undo** reverses it. The page opens at Start when no items are waiting for review.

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

To read only some types now, add `--types pdf,jpg` to `organize`, `import` or `analyze`. `document`, `photo` and `video` stand for all types
of a kind, and `folder` for folders kept as one item. The others wait until you run `sorta analyze`.

- `apply` **copies** by default. On APFS the copies take no extra space. `apply --move` moves the originals.
- `sorta undo` reverses the latest step, a decision or a change to files, and says what it did. Repeat it to go
  further back. **Undo** in the review page reverses only the operation you saw there, so a double click undoes one.
- `sorta dupes` lists identical files. Files are compared by content, so equal names never make a duplicate and different
  names never hide one. **Find duplicates and bad files** also points out different files with the same name, such as
  `report.pdf` and `report (1).pdf`, and says how much of their text is the same.

The review page has one list for each step, and the actions of a list stand above it:

1. **To review**: check the name and group, then approve or skip. **Approve … the AI is sure about** shows those items first.
2. **Approved**: copy or move the listed items into the library.
3. **In library**: what is done. **Undo** at the top names the change it reverses, such as "Undo copying 3 items".

**One at a time** shows an item large, with the others in a strip below it. Beside it stand the old name, the new one and its place among the
files of your library, with **Approve** (A) and **Skip** (S). J and K go to the next and the previous item. **List** shows old and new names
below each other, and approves a row with one click. A narrow window always shows the list.

The **Filter** list narrows the open list by type, year, organization, person, place, topic or event. Each filter in use shows as a
chip; two of the same kind show items with either. A search covers the open list, and so do the actions: with a search, only the items you see are approved, copied or moved. **Problems**
is the exception: it shows all problem items and extra copies before you confirm. The address keeps the list, search
and order, so a reload brings them back. The page asks before it drops edits you have not saved.

**Work on many items at once**: tick them, or use **Select all** above the list; Shift-click ticks a range. The actions for the ticked
items then stand on top, each with the number of items it changes: approve, skip, back to review, copy or move into the library, change
the group, add or remove a tag, rename, set aside, and move the originals to the Trash.

**Undo** takes back one step at a time, in order: approvals, skips, tags, groups and typed details as well as copies, moves, new names
and the Trash. The button names the step, and Command or Control + Z does the same. What changed again since then stays. Undoing a copy
leaves the item approved, as it was before; the next Undo takes back the approval. `sorta undo` works through the same steps.

## Sorta never erases your files

The one way to delete is **Move originals to Trash…**, and only you can start it. It first lists the files:

- **With another copy**, such as the library file: the original goes only after Sorta has read that copy again and found it identical.
- **Without another copy**: these go only when you tick their box.

Only the files you chose go. A chosen item stands for one file: its identical copies in other places stay, unless you tick the box for
them. In the details of an item with several copies, each copy has its own **To Trash…** button.

Undo puts them back until you empty the Trash, and Finder's **Put Back** works too. An original that changed since Sorta read it stays.
On a disk without a Trash, such as some network drives, files stay as well.

In all other work, files are renamed into place and never replace another file. Each move is recorded
before it happens, so an interrupted one can still be undone. The single exception is a move to another disk:
the original goes only after its copy is flushed and both sides are hashed again.
Files that you delete, rename or move in the Finder leave the lists when you return to the page, and are listed under **Not found**. Sorta
keeps what it knows about them: an item comes back when its file or disk does, or when you read the folder it is in now.
This is not a backup: keep Time Machine or similar for disk failure and for what you delete yourself.

Files that need a look are listed under **Problems**. **Problems > Set aside problems and copies** in the review page, or `sorta triage`, moves them:

```
~/Sorta/_To Verify/
  Duplicates/        identical copies; one is proven to remain before any is moved
  Similar Photos/    smaller or re-saved versions of a photo you also have
  Damaged/           empty, cut short or unreadable
  Low Quality/       very blurry, dark, washed out or tiny photos
  Chosen by You/     what you set aside yourself
  Undone Copies/     library copies from an undone filing
  What was moved.csv where each file came from and why
```

Under **Set aside** in the review page, put back what you want to keep and move the rest to the Trash. `sorta triage --dry-run` shows
the list first, and **Not a problem** keeps a file where it is.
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

Every list of groups in the review page ends with **New group…**: it adds a group and chooses it right there. Links such as
**Edit groups…**, **Name patterns…** and **Make a rule…** open the same settings in a panel beside the item.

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

Open **People (faces)** in the review page and choose **Turn on**. Sorta adds the OpenCV package, downloads two small models (39 MB) and
finds the faces in the photos it knows. The same in the terminal:

```sh
uv tool install ".[faces]" --force
sorta faces setup
```

When you update Sorta, install it with `".[faces]"` instead of `.`; otherwise the package is removed, and you turn it on again.

**Examples.** Sorta groups similar faces from your own photos; type a name once per group. Five to ten varied
faces per person work best (light, angle, glasses, age). For children add examples from different ages.

**Mistakes teach it too.** "Is this right?" shows the least certain matches first. A No becomes a counter-example,
which is what separates siblings and other look-alikes.

**Single faces.** Every photo lists its faces: give one a name to add it to that person's examples. If a face was missed,
click **Mark a face that was missed** and draw a box around the head. Boxes without a clear face are refused, because
they would spoil the examples. Under People you can open a person's examples and take out poor ones.

**Rename a person** with **Rename…** beside their name under People. Their faces, examples and tags and your rules get the new name.
Files and folders that Sorta named after the person follow, once you confirm the list; Undo restores the old file names, but not the person's.
Names you typed for files stay. If the name belongs to someone else already, Sorta asks before it joins the two, which cannot be undone.

You can also use folders, then run `sorta faces learn`. Each picture must show exactly one face:

```
~/Sorta/People/Anna/        photos of Anna
~/Sorta/People/Anna/not/    people often mistaken for Anna
```

**Examples are kept apart from your files.** What Sorta learned about a person, with the cut-out faces, is stored in the library's
`.sorta` folder (`sorta.db` and `people/`). You can delete, move or edit the photos, or empty the `People` folder after learning, and
Sorta still knows the person. To take an example away, click it under People.

Names become `person:` tags. Faces found in photos are stored only in `.sorta` too.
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

## Your own rules

A rule says: files that this search finds get this folder, this name, or both. The first rule that fits wins, and all other files
follow the general settings. Write rules under **Workflows**, which shows what a rule would do before you add it, or:

```sh
sorta rules add "type:invoice org:acme" --folder "Flat/{yyyy}" --name "{yyyy}-{mm} {org} {title}"
sorta rules                          # the list, with the number of files each one fits
sorta rules remove 1
```

The folder is inside the library and may have up to five levels. Folders apply to sorting, names also to renaming in place.
`{org}`, `{place}` and `{type}` are written in lower case, as in the tags; to have `ACME`, write the word itself in the rule.

**Sorta suggests rules** from what you do by hand, and uses none before you accept it:

- When you type names of the same form for two or more files.
- When you show it a folder that is already in order: read it under **Start**, then choose **Learn from …** under **Workflows**, or run
  `sorta import <folder>` and `sorta rules learn <folder>`. At least three files must share a habit.

**To another computer:** `sorta workflow export work.json` there, `sorta workflow import work.json` here, or the same under
**Workflows**. The file holds your rules, groups, name patterns and task settings. It holds no files, tags or faces, but rules and
groups may name people or companies. Your own rules stay first, unless you add `--replace`.

## Tags and search

Tags have a facet: `type`, `event`, `topic`, `org`, `person`, `place`, `year`. On macOS they are also written as Finder tags on
filed files, so Finder can use them. Search covers titles, tags, summaries, synonyms and text inside files.

| Query | Finds |
| --- | --- |
| `beach sunset` | both words (either word if nothing has both) |
| `"exact phrase"` | the phrase |
| `org:acme* year:2024` | tags by facet, `*` as wildcard; `tag:x` for any facet |
| `kind:photo category:travel ext:heic status:applied` | file properties |
| `type:invoice,receipt` | either of them; the same as `type:invoice type:receipt`, also for `year`, `kind`, `category` and `ext` |
| `person:anna person:ben` | both together; `person:anna,ben` finds either |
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
