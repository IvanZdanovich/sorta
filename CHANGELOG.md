# Changelog

## 0.2.0 - 2026-12-27

- **Start page:** choose a folder and one or more tasks: sort, rename in place, find duplicates and bad files, or tag for search.
- **Settings for each task**: name patterns, what folders stand for, your own groups, and which bad files to look for.
- **A list of proposals for each task**: open a file to see what is in it, and change its name or group before anything happens.
- **Clearer names**: titles stay in the language of the document, the type comes last, and equal names get a short code instead of
  a number at the end. `sorta rename` offers the new names for files that are already filed.
- **llama.cpp is the default** in place of Ollama. Sorta starts and stops it. Get the model with `sorta ai --download`, or keep
  using Ollama with `sorta ai --provider ollama`.
- **Choose the AI**: llama.cpp, Ollama, LM Studio or another OpenAI-compatible server on your computer, and any model it offers.
- **Naming conflicts are highlighted**: different files with the same name, and files that would get the same new name.
- Folders of the library can also stand for months, types, persons or places.
- **Rename originals in place**, with a preview and undo.
- Dropdown lists open next to their box and look like the rest of the page.
- A link to support the project.

### Upgrade from 0.1.0

Install llama.cpp and run `sorta ai --download` (5.2 GB), or run `sorta ai --provider ollama` to stay with Ollama and `gemma4:e4b`.
On the 119 test files the new default put 115 in the right group and was wrong on 2 of the 43 it marked "high" confidence; Ollama put
117 right with none of 73 wrong. Look over the plan of `sorta organize` before you confirm.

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
