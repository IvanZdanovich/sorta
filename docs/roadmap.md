# Roadmap

Written 2026-12-26. Ordered by what protects or helps the user most; each item says when it is done.

## Verified so far

| What | How |
| --- | --- |
| Swift helper: PDF text, OCR, EXIF, GPS, video dates and frames, locked and damaged files | `tests/test_live.py` on macOS 27, Apple Silicon |
| Sorting with Gemma 4 E4B, filing, Finder tags as macOS reads them, undo | same test; 8 invented files |
| Review page in Chromium: approve, edit, file, set aside, undo, narrow windows, axe scan in light and dark | `tests/test_review_page.py` in CI |
| Linux: PDFs, pictures, videos, OCR, then sorting with the same model | `tests/test_media.py` in CI; `sorta organize` by hand in a Debian container |

Not verified: real personal files in quantity, face recognition with real faces, the review page in Safari and Firefox
or with a screen reader, Intel Macs, and video formats other than H.264.

## 1. Measure sorting quality

`evals/` holds 119 labelled cases. With the default model, 115 land in the right group and 2 of the 43 marked "high"
confidence are wrong ([results and their limits](../evals/README.md)). They are invented and tidier than real files, so:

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

- **Try-out with about five people**, to see whether they understand To review, Approved and In library as separate steps.
- **Publish on PyPI**, under another package name, because `sorta` is taken there.

## Later, if wanted

- `sorta watch <folder>`: analyze new files as they arrive; filing still asks.
- Place names from GPS positions, using an offline list.
- Speech in videos as searchable text, with a local model.
