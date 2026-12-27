# Bitextual dictionaries

Small offline dictionaries for [bitextual-epub](https://github.com/anaxonda/bitextual-epub), used by its web reader and its KOReader plugin.

Each file holds the words of one language, with definitions in English, inflected forms and grammar, made from [Wiktionary](https://en.wiktionary.org/).

**The dictionary files aren't here yet.** They will be added when they are ready.

## Making them

```
python3 tools/build.py <folder> <Language> ...
```

For example `python3 tools/build.py out French`. It downloads the machine-readable Wiktionary data for that language from [kaikki.org](https://kaikki.org/) (Wiktextract), reading it as it downloads. Nothing large is kept.

## Licence

The text comes from Wiktionary's contributors. The dictionaries are under [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/), as Wiktionary is. Each word's page on Wiktionary lists its authors.

What was changed: entries are shortened, and forms and definitions are rearranged for quick lookup.

Data extracted by [Wiktextract](https://github.com/tatuylonen/wiktextract).
