# Bitextual dictionaries

Small offline dictionaries for [bitextual-epub](https://github.com/anaxonda/bitextual-epub), used by its web reader and its KOReader plugin.

Each file holds the words of one language, with definitions in English, inflected forms and grammar, made from [Wiktionary](https://en.wiktionary.org/).

## Languages

Each file is `<code>.dict`; `index.json` lists them.

| Language | File | Size |
|---|---|---|
| Ancient Greek | [grc.dict](grc.dict) | 6.9 MB |
| Arabic | [ar.dict](ar.dict) | 8.4 MB |
| Catalan | [ca.dict](ca.dict) | 2.8 MB |
| Chinese | [zh.dict](zh.dict) | 7.3 MB |
| Czech | [cs.dict](cs.dict) | 3.8 MB |
| Danish | [da.dict](da.dict) | 1.7 MB |
| Dutch | [nl.dict](nl.dict) | 4.0 MB |
| English | [en.dict](en.dict) | 38.7 MB |
| French | [fr.dict](fr.dict) | 6.2 MB |
| German | [de.dict](de.dict) | 9.1 MB |
| Greek | [el.dict](el.dict) | 4.0 MB |
| Hebrew | [he.dict](he.dict) | 2.0 MB |
| Hindi | [hi.dict](hi.dict) | 1.9 MB |
| Hungarian | [hu.dict](hu.dict) | 9.1 MB |
| Italian | [it.dict](it.dict) | 10.2 MB |
| Japanese | [ja.dict](ja.dict) | 8.0 MB |
| Korean | [ko.dict](ko.dict) | 4.1 MB |
| Latin | [la.dict](la.dict) | 13.5 MB |
| Norwegian Bokmål | [nb.dict](nb.dict) | 1.9 MB |
| Persian | [fa.dict](fa.dict) | 1.0 MB |
| Polish | [pl.dict](pl.dict) | 9.7 MB |
| Portuguese | [pt.dict](pt.dict) | 6.7 MB |
| Romanian | [ro.dict](ro.dict) | 5.0 MB |
| Russian | [ru.dict](ru.dict) | 11.8 MB |
| Spanish | [es.dict](es.dict) | 10.6 MB |
| Swedish | [sv.dict](sv.dict) | 5.7 MB |
| Turkish | [tr.dict](tr.dict) | 7.0 MB |
| Ukrainian | [uk.dict](uk.dict) | 4.8 MB |

The web reader downloads them by itself, when you press Download. For KOReader, put the files you want in the folder `koreader/bitextual`.

## Making them

```
python3 tools/build.py <folder> <Language> ...
```

For example `python3 tools/build.py out French`. It downloads the machine-readable Wiktionary data for that language from [kaikki.org](https://kaikki.org/) (Wiktextract), reading it as it downloads. Nothing large is kept.

Then add the list of common words, which suggestions while typing come from:

```
uv run --no-project --with wordfreq python tools/common.py <folder> <other folder> fr ...
```

## Licence

The text comes from Wiktionary's contributors. The dictionaries are under [Creative Commons Attribution-ShareAlike 4.0](https://creativecommons.org/licenses/by-sa/4.0/), as Wiktionary is. Each word's page on Wiktionary lists its authors.

What was changed: entries are shortened, and forms and definitions are rearranged for quick lookup.

How common words are comes from [wordfreq](https://github.com/rspeer/wordfreq) by Robyn Speer, whose data is also under CC BY-SA 4.0. The lists here are cut to the words in each dictionary.

Data extracted by [Wiktextract](https://github.com/tatuylonen/wiktextract).
