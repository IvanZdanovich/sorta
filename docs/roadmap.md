# Roadmap

Written 2026-12-26. Ordered by what protects or helps the user most; each item says when it is done.

## Verified so far

| What | How |
| --- | --- |
| Swift helper: PDF text, OCR, EXIF, GPS, video dates and frames, locked and damaged files | `tests/test_live.py` on macOS 27, Apple Silicon |
| Sorting with `gemma4:e4b`, filing, Finder tags as macOS reads them, undo | same test; 8 invented files |
| Linux: PDFs, pictures, videos, OCR, then sorting with the same model | `tests/test_media.py` in CI; `sorta organize` by hand in a Debian container |

Not verified: real personal files in quantity, face recognition, the review page in a browser, Intel Macs, and
video formats other than H.264.

## 1. Measure sorting quality

Eight files show that the parts work together, not how often the model is right.

- **Labelled evaluation set.** About 100 invented or freely licensed files over all groups, in English, German and
  Polish, scored for group, date and confidence. *Done when* one command prints accuracy per group and how often
  "high" confidence is wrong. `organize` files those without review, so that second number matters most.
- **Trial on a real folder.** Copy mode, a few hundred files, noting each correction. *Done when* the corrections are
  sorted by cause and the frequent causes are in the evaluation set.

## 2. Fix what the live run showed

- **Move filed items after a layout change.** `sorta layout year` affects only new items, so a library can end up with
  both kinds of folders. *Done when* `sorta layout year --refile` moves them, with `--dry-run` and undo.
- **People are not organizations.** The parties of a lease were tagged `org:`, so the contract was named after one.
- **Finder tags on folders** kept whole. They get none today.

## 3. Finish Linux

- Read `.doc` and `.rtf` with LibreOffice or antiword when installed.
- Count people with the face detector that the `faces` extra already brings, for portrait, duo and group.
- Keep downloaded models in `~/.cache/sorta` instead of `~/Library/Caches`, moving existing ones.

## 4. Keep it dependable

- **Type checks in CI.** mypy reports 20 errors, mostly missing annotations. Fix them, then add it to CI.
- **Browser tests** for the review page: approve, edit, set aside, put back, undo.
- **Releases.** A version number, a changelog and a published package, so installing needs no checkout.

## Later, if wanted

- `sorta watch <folder>`: analyze new files as they arrive; filing still asks.
- Place names from GPS positions, using an offline list.
- Speech in videos as searchable text, with a local model.
