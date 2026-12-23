# Sorta

Reviews, sorts, tags and searches your documents, photos and videos with AI that runs on your Mac.
File contents are only sent to the local Ollama server.

## Setup

Needs macOS, Python 3.11+, the Xcode command line tools and [Ollama](https://ollama.com).

```sh
ollama pull gemma4:e4b
uv tool install .
sorta doctor
```

## Use

```sh
sorta import ~/Downloads ~/Desktop   # find, analyze and tag (sources are only read)
sorta review                         # check, edit, approve and file in the browser
sorta search "electricity year:2024 type:invoice"
```

Without the browser: `sorta approve` (only high-confidence items, or `--all`), `sorta apply --dry-run`,
`sorta apply`. An interrupted import continues where it stopped with `sorta analyze`.

- `apply` **copies** by default. On APFS the copies take no extra space. `apply --move` moves the originals.
- `sorta undo` reverses the latest filing or setting aside, and can be repeated to go further back.
- `sorta dupes` lists identical files.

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
| Photos, videos | `{yyyy}_{mm}_{who\|event\|shot\|place\|group}` | `2025_07_Anna_Ben`, `2025_07_birthday`, `2025_07_duo`, `2025_07_portrait_02` |
| Documents | `{yyyy}_{mm}_{type}_{org\|title}` | `2024_03_invoice_city-power` |

`{a|b}` uses the first part that is known. Equal names are numbered in order of time. Change the patterns and see examples
under **File names** in the review page, or with `sorta names --media "{yyyy}_{mm}_{dd}_{event}_{who}"`.
`sorta names` lists all parts.

`sorta rename --dry-run` shows filed items that do not follow the pattern, for example after changing it or naming more
faces; `sorta rename` renames them and `sorta undo` restores the old names. Originals outside the library keep their names,
and the original name stays searchable.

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
`sorta faces forget Anna` removes what was learned about one person, `--everyone` removes all face data.

## Library

```
~/Sorta/
  Documents/Finance/Invoices/2024/2024_03_invoice_city-power.pdf
  Photos/2025/2025-07/Travel/2025_07_Anna_Ben.heic
  Videos/2025/2025-07/Events/...
  .sorta/            catalogue, search index and previews
```

A photo of a receipt or letter goes to `Documents`. Use another folder with `--library` or `$SORTA_LIBRARY`.

## Tags and search

Tags have a facet: `type`, `event`, `topic`, `org`, `person`, `place`, `year`. They are also written as Finder tags on
filed items, so Finder can use them. Search covers titles, tags, summaries, synonyms and text inside files.

| Query | Finds |
| --- | --- |
| `beach sunset` | both words (either word if nothing has both) |
| `"exact phrase"` | the phrase |
| `org:acme* year:2024` | tags by facet, `*` as wildcard; `tag:x` for any facet |
| `kind:photo category:travel ext:heic status:applied` | file properties |
| `issue:any` | flagged files; also `damaged`, `low-quality`, `similar` |
| `after:2024-01 before:2024-06` | date range, June included |
| `-topic:work` | everything except |

## How it decides

1. Apple Vision, PDFKit and AVFoundation extract text (with OCR), scene labels, dates and four video frames.
2. A local vision model writes the title, summary, category and tags.
3. Plain code checks the answer: names must occur in the content, dates must be plausible, and clear types
   such as invoice or receipt set the folder. Items that needed correction, or have only a file date, are never "high" confidence.

Change the model with `$SORTA_MODEL`.

## Limits

Speech in videos is not transcribed, and GPS positions are stored but not turned into
place names. Files that exist only in iCloud are skipped, as is anything inside a Photos library.
AVI, MKV and WebM may not decode; they are then catalogued by name and date.
Quality checks are careful guesses: light blur and motion blur in one direction pass, and fog or night shots may be flagged.

## Tests

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
```
