# Changelog

## Unreleased

- **Review one item at a time**: the picture or text is large in the middle, the others wait in a strip below, and Approve and Skip stand
  beside it. The first item opens by itself.
- **See what approving leads to**: the details show the old name and the new one, and the place among the folders and files of your library.
- **List**: the second view shows old and new names below each other, with a button to approve each row. It replaces the grid of cards, and
  narrow windows always use it.
- **Start and the lists now stand above Set up** in the sidebar, with icons. The page has its own typeface, which is part of Sorta.
- **Documents show their first lines on their card**, so that you can tell them apart without opening them. Before, each showed only its type.
- **A calmer review page**: green marks only the main action and what is selected, the Trash and other rare actions stand back, fields have a
  clearer outline, and spaces, type sizes and corners follow one scale in light and dark.

## 0.5.0 - 2027-01-01

- **Choose which file types the AI reads now**, by extension, such as PDF, JPG or MP4. Start lists the types of a folder with their number
  of files before anything is read. The AI then reads one type after the other. While it reads, you see about how long each type takes, and
  can put a type off or take it back. Types that wait are read later with one click. In the terminal: `sorta analyze --types pdf,jpg`.

## 0.4.1 - 2026-12-31

- **Examples of a person are kept apart from your files**, with their own cut-out pictures. Before, they were lost when Sorta dropped a
  photo, for example after it was edited. Existing examples are moved over when the library is opened. `sorta faces learn` now adds
  examples and no longer takes away those whose picture has left the folder.
- **Rename a person** in the People panel. Tags, rules and the files and folders named after them follow. Before, only single faces
  could get another name, and each one then counted as an example of who the person is not.
- **Turn on face recognition in the People panel.** It installs what is missing, shows how far it is, and says why if something fails.
- **Only the files you choose go to the Trash.** Before, choosing one item also moved all its identical copies, in any folder. Now they
  stay and are named in the question, with a box to move them too. In the details, each copy has its own **To Trash…** button.
- **Files deleted, renamed or moved outside Sorta leave the lists** when you return to the page, and are listed under **Not found**. An item
  comes back when its file or disk does. Files deleted from _To Verify leave **Set aside** too.

### Upgrade from 0.4.0

Install with `uv tool install ".[faces]" --force --reinstall` if you use faces; without `[faces]` the face package is removed. Do not go
back to an older version with the same library: it does not know the examples that were moved. For a way back, stop Sorta and copy the
library's `.sorta` folder first.

## 0.4.0 - 2026-12-30

- **Undo works after a renamed file was edited** and its folder read again. Before, it failed every time.
- **Files set aside stay listed**, also after the file that was kept has been edited and read again. The same goes for files in the Trash.
- **Undo goes on past a copy that has to stay** in the library, because it was edited or its original is gone. It says so once.
- **One odd file no longer stops the reading of a folder.** It is listed under Failed, and the others are read.
- **Long names in other alphabets**, such as Cyrillic, keep their type at the end, and equal ones are kept apart by a code.
- A folder that holds the Sorta library is never treated as one item.
- **A list that is slow or fails to load** no longer shows the items of the list before it, nor a button to copy them.
- **A double click on Approve or Skip** decides about one item only.
- **The Back button of the browser** returns to the list before. On a phone, the menu closes after you choose a list.
- Failed items can be tagged, and what you type on them stays when they are read later.
- A damaged file no longer brings up "Read again" each time, and undoing "Set aside" also removes its note.
- Many requests at once are all answered, and a closed browser tab prints no errors in the terminal.

## 0.3.0 - 2026-12-30

- **Your own rules**: files that a search finds get the name and the folder you choose, such as `Flat/{yyyy}`.
- **Sorta learns your habits**: it suggests rules from names you type and from folders you already keep in order.
- **Take your workflow to another computer** in one file, with `sorta workflow export` and `import` or on the page.
- **Work on many items at once**: tick items, a range or a whole list, then approve, skip, copy, move, group, tag, rename or set aside.
- **Move originals to the Trash**, one or many. Sorta checks the remaining copy first, asks before a file without a copy goes, and Undo
  puts them back until you empty the Trash. Until then they are listed under **In Trash** only.
- **Undo covers decisions too**: approvals, skips, groups, tags and typed details, step by step with file changes. Command or Control + Z
  works as well. After undoing a copy, items are approved again, as before the copy, instead of back in To review.
- **Search in long lists of choices**: lists with more than 5 choices have a search field.
- **One Filter list** in place of the long lists of tags at the side. It offers what occurs in the open list, and shows filters in use as chips.
- **Set up beside the work.** Groups, file names, workflows and people open in a side panel over any list. Links stand where a setting is
  used, and every list of groups ends with **New group…**, which adds the group and chooses it there.
- **Workflows** has its own place under **Set up**, with your rules, suggestions and the file for another computer.
- **Clearer review page**: each list has a title, says what it is for, and shows only its own actions, with the number of items they cover.
  "File approved" is now "Copy 3 items to library" in the Approved list, and "Undo last" says what it undoes.
- **Actions follow your search**: approving, copying and moving cover the items in the list, not hidden ones.
- An approval can be taken back with **Back to review**.
- **Several filters work together**: two types, years, kinds, categories or extensions now find files with either one. Before, they
  found nothing. `person:anna,ben` finds either person, and `person:anna person:ben` still finds both together.
- With a pattern built on the code, further identical copies keep their names instead of being offered new ones.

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
