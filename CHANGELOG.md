# Changelog

## 0.1.0 - 2026-12-27

The first release. Sorta reviews, sorts, tags and searches documents, photos and videos with AI that runs on your own computer.

### What it does

- **Sort a folder in one go** with `sorta organize`: it analyzes, shows the plan, asks, then files copies.
- **Review in the browser** with `sorta review`: check, edit, approve, file, set aside and undo.
- **Search** by words, tags, dates and file type, including the text inside files.
- **Groups you describe** in plain language, and file names built from patterns you choose.
- **Undo** for filing, setting aside, group moves and renames.
- **Nothing is deleted or overwritten.** Filing copies by default; damaged and duplicate files are set aside for you to check.

### Requirements

Python 3.11 or newer and [Ollama](https://ollama.com) with `gemma4:e4b`. macOS also needs the Xcode command line tools. On Linux,
see the setup section of the README for pictures, videos and OCR.

### Known limits

- Tested on invented files, not yet on large real collections. Keep a backup, and start with copies rather than `--move`.
- Face recognition is experimental: it has not been tested with real faces.
- The review page is tested in Chromium, not in Safari, Firefox or with a screen reader.
- Linux does not count people in photos, reads no text from old `.doc` and `.rtf` files, and has no Finder tags.
- `sorta layout` applies to newly filed items only; filed ones stay where they are.
