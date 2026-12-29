#!/usr/bin/env python3
"""Makes the reader's offline dictionaries.

    python3 tools/dictionary/build.py OUT French Spanish ...

Each comes from kaikki.org's extract of English Wiktionary (CC BY-SA 4.0),
read as it downloads: nothing large is kept. A dictionary holds what the
reader's popup shows: a word's kinds and meanings, and for an inflected form
the word it belongs to. OUT/<code>.dict is

    "BTDICT1\\n", the index's length (4 bytes, little-endian), the index
    (deflated JSON), then the parts (each deflated)

The index is {"lang","name","date","words","tables","parts":[[first word, start,
length]]}. "tables" lists the kinds whose forms aren't in tables ("*" is all):
of any other kind, a word without a table has no other forms.
Parts are lines sorted by the word's UTF-8 bytes:

    word TAB kind TAB base word TAB meaning US meaning ... [TAB gender]

The base word is there for forms only; with a "+" after it, the word also has
meanings of its own, after the first. A form known only from its word's table
has no meaning.

A word with a table of forms has one more line, its kind after a "#":

    word TAB #kind TAB TAB group US group ...

A group is "name=key:form,form;key:form", where a key is a person (1 to 3),
a number (s, p, d) and genders (m, f, n, c), each only where it matters. A form
is written as the count of letters to take off the word's end, then what to
put there: "1ba" makes costaba of costar. So regular words have equal lines,
which take up almost nothing. "0" is the word itself; a form that shares no
beginning with the word is written whole after a "!".

A word with example sentences has a line for them, its kind after a "!":

    word TAB !kind TAB TAB example US example ...

An example is its text, then RS and the translation when there is one. The word
itself is between two \\x02 characters.
"""

import datetime
import gzip
import http.client
import itertools
import json
import os
import re
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.parse
import urllib.request
import zlib

CODES = {
    "Arabic": "ar", "Catalan": "ca", "Chinese": "zh", "Czech": "cs",
    "Danish": "da", "Dutch": "nl", "Finnish": "fi", "French": "fr",
    "German": "de", "Greek": "el", "Hebrew": "he", "Hindi": "hi",
    "Hungarian": "hu", "Italian": "it", "Japanese": "ja", "Korean": "ko",
    "Latin": "la", "Persian": "fa", "Polish": "pl", "Portuguese": "pt",
    "Romanian": "ro", "Russian": "ru", "Spanish": "es", "Swedish": "sv",
    "Turkish": "tr", "Ukrainian": "uk", "Vietnamese": "vi",
    "Ancient Greek": "grc", "English": "en",
    "Norwegian Bokmål": "nb",
}
KINDS = {
    "adj": "Adjective", "adv": "Adverb", "conj": "Conjunction",
    "det": "Determiner", "intj": "Interjection", "name": "Proper noun",
    "noun": "Noun", "num": "Numeral", "prep": "Preposition",
    "pron": "Pronoun", "verb": "Verb", "phrase": "Phrase",
    "prep_phrase": "Prepositional phrase", "contraction": "Contraction",
    "article": "Article", "particle": "Particle", "postp": "Postposition",
    "character": "Letter", "prefix": "Prefix", "suffix": "Suffix",
    "abbrev": "Abbreviation", "classifier": "Classifier",
    "proverb": "Proverb", "counter": "Counter", "romanization": "",
}
# notes on spelling and usage, not inflections (as in reader-lookup.ts)
NOT_A_BASE = re.compile(
    r"^(misspelling|ellipsis|eye dialect|nonstandard|obsolete|archaic|dated|"
    r"rare|pronunciation spelling|abbreviation|initialism|acronym|clipping|"
    r"contraction|synonym)\b", re.I)
SKIP = {"romanization", "soft-redirect", "hard-redirect"}
PART = 96 * 1024
MOST = 220


# languages whose nouns have a gender, and how a heading marks it
GENDERED = {
    "ar", "ca", "cs", "da", "de", "el", "es", "fr", "grc", "he", "hi", "it",
    "la", "nb", "nl", "pl", "pt", "ro", "ru", "sv", "uk",
}
GENDERS = {"m": "masculine", "f": "feminine", "n": "neuter", "c": "common"}


def gender(entry):
    """A noun's gender, from its heading: "Band m (strong, genitive…)"."""
    if entry.get("pos") not in ("noun", "name"):
        return ""
    for head in entry.get("head_templates", []):
        text = re.sub(r"\([^()]*\)|\[[^\[\]]*\]", " ", head.get("expansion", ""))
        # an open bracket left over: the extract cut nested ones short
        marks = re.split(r"[(\[]", text)[0].split()[1:]
        found = list(dict.fromkeys(GENDERS[m] for m in marks if m in GENDERS))
        if found:
            return " or ".join(found) + (" plural" if "pl" in marks else "")
    return ""


def clean(text):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > MOST:
        text = text[:MOST].rsplit(" ", 1)[0] + "…"
    return text


def line(entry, code):
    """The entry as (word, line), or None when it has nothing to show."""
    word = entry.get("word", "")
    if not word or len(word) > 60 or entry.get("pos") in SKIP:
        return None
    base, forms, own = "", [], []
    for sense in entry.get("senses", []):
        glosses = sense.get("raw_glosses") or sense.get("glosses") or []
        glosses = [g for g in glosses if g]
        if not glosses:
            continue
        of = (sense.get("form_of") or [{}])[0].get("word", "")
        if of and of != word and not NOT_A_BASE.match(glosses[0]):
            base = base or of
            text = " ".join(dict.fromkeys(glosses))
            kept = forms
        else:
            # the main meaning; a bare heading takes its first detail along
            text = glosses[0]
            if len(glosses) > 1 and (len(text) < 25 or text.endswith(":")):
                text = f"{text} {glosses[1]}"
            kept = own
        text = clean(text)
        if text and text not in kept:
            kept.append(text)
    defs = own[:4] if own else forms[:3]
    if own and base and forms:
        # both a word and a form of another: said first
        defs = [forms[0], *own[:3]]
    if not defs:
        return None
    kind = KINDS.get(entry.get("pos", ""), entry.get("pos", "").capitalize())
    mark = "" if not base else base if not own else f"{base}+"
    return word, "\t".join((word, kind, mark, "\x1f".join(defs))) + (
        f"\t{of}" if (of := code in GENDERED and gender(entry)) else "")


MOST_EXAMPLES = 3
LONGEST_EXAMPLE = 160


def marked(text, places):
    """The text with \x02 around the word."""
    text = re.sub(r"[\x00-\x1f]", " ", text)
    for start, end in sorted(places or [], reverse=True):
        if 0 <= start < end <= len(text):
            text = f"{text[:start]}\x02{text[start:end]}\x02{text[end:]}"
    return re.sub(r" +", " ", text).strip()


def examples(entry, code):
    """The entry's best few examples as one line's text, or ""."""
    found = []
    for sense in entry.get("senses", []):
        if sense.get("form_of"):
            continue
        for number, example in enumerate(sense.get("examples", [])):
            text = example.get("text", "")
            told = example.get("translation") or example.get("english") or ""
            # some quotations have their source, "2015, ...", for a text
            if (not text or len(text) > LONGEST_EXAMPLE
                    or len(told) > LONGEST_EXAMPLE * 1.5
                    or re.match(r"(c\. ?|a\. ?)?\d{4}\b", text)
                    or not told and (code != "en" or example.get("type") != "example")):
                continue
            # sentences made as examples first, one of each meaning before a second
            rank = (example.get("type") == "quotation",
                    " " in text and len(text.split()) < 4, number)
            shown = marked(text, example.get("bold_text_offsets"))
            if told:
                shown += "\x1e" + marked(told, example.get("bold_translation_offsets"))
            found.append((rank, shown))
    found.sort(key=lambda x: x[0])
    return "\x1f".join(list(dict.fromkeys(x for _, x in found))[:MOST_EXAMPLES])


NOT_FORMS = {"romanization", "table-tags", "inflection-template", "class",
             "canonical", "alternative", "obsolete", "archaic", "auxiliary"}


# Marks that tables show but books don't print: stress, vowel length, vowel points
UNPRINTED = {code: re.compile(marks) for codes, marks in (
    (("ru", "uk"), "[\u0300\u0301]"), (("la",), "[\u0304\u0306]"),
    (("ar", "fa"), "[\u064b-\u0652\u0670]"), (("he",), "[\u0591-\u05bd\u05bf-\u05c7]"),
) for code in codes}


def printed(text, code):
    """The form as books print it."""
    if code not in UNPRINTED:
        return text
    plain = UNPRINTED[code].sub("", unicodedata.normalize("NFD", text))
    return unicodedata.normalize("NFC", plain)


def spellings(word, code):
    """Other ways the word is printed: Russian ё is mostly printed as е."""
    return [word.translate({0x451: 0x435, 0x401: 0x415})] if code == "ru" and re.search("[ёЁ]", word) else []


# languages whose forms stand in the heading ("troll n (definite singular trollet, …)"), not in a table
HEADED = {"nb"}


def table(entry, code):
    """The forms in the entry's tables. What each is isn't kept: the
    extract mislabels some (Turkish sattı as a second person)."""
    for form in entry.get("forms", []):
        text, tags = form.get("form", ""), form.get("tags", [])
        if (not (form.get("source") or code in HEADED) or not text or text == entry["word"]
                or len(text) > 40 or " " in text or text in "-–—"
                or NOT_FORMS.intersection(tags)):
            continue
        text = printed(text, code)
        if text != entry["word"]:
            yield text
        yield from spellings(text, code)


# In a table, but not what a reader looks for in one
RARE = NOT_FORMS | {
    "archaic", "dated", "rare", "dialectal", "nonstandard", "colloquial",
    "combined-form", "diminutive", "augmentative", "endearing", "pejorative",
    "error-unrecognized-form", "error-unknown-tag", "vos-form", "historical",
    "proscribed", "uncommon", "misspelling", "abbreviation", "romanization",
    "possessed-form", "possessed-single", "possessed-many", "possessive",
    "emphatic", "multiword-construction", "negative", "reflexive", "regional",
}
PERSONS = {"first-person": "1", "second-person": "2", "third-person": "3"}
NUMBERS = {"singular": "s", "plural": "p", "dual": "d"}
SEXES = {"masculine": "m", "feminine": "f", "neuter": "n", "common": "c"}
# how a name is said: "past participle", "present indicative passive"
ORDER = [
    "definite", "indefinite", "strong", "weak", "mixed", "attributive",
    "predicative", "comparative", "superlative", "nominative", "genitive",
    "dative", "accusative", "animate", "inanimate", "ablative", "instrumental",
    "prepositional", "locative", "vocative", "past", "present", "non-past",
    "future", "imperfect", "preterite", "pluperfect", "perfect", "historic",
    "perfective", "imperfective", "dependent", "adverbial", "indicative",
    "subjunctive", "subjunctive-i", "subjunctive-ii", "conditional",
    "imperative", "optative", "infinitive", "participle", "gerund",
]
RANK = {name: i for i, name in enumerate(ORDER)}
MOST_FORMS = 400


def ending(word, form):
    same = 0
    while same < min(len(word), len(form)) and word[same] == form[same]:
        same += 1
    return f"{len(word) - same}{form[same:]}" if same else f"!{form}"


# Tables that come out of the extract under the wrong persons or tenses
MISLABELED = {"tr"}
MISLABELED_VERBS = {"pl", "grc"}
# said by the person already, or true of every form
NEEDLESS = {"indicative", "second-person-semantically", "imperfect-se"}


def naming(rest, entry, code):
    """What the reader calls these tags: "present subjunctive"."""
    rest = {t for t in rest if t not in NEEDLESS}
    if code in ("es", "pt", "ca", "it"):
        rest -= {"informal", "formal"}
    if code == "de" and entry.get("pos") in ("noun", "name"):
        rest -= {"definite", "indefinite"}
    if rest & {"present", "imperfect", "infinitive"}:
        rest.discard("imperfective")
    if rest & {"dependent", "infinitive"}:
        rest.discard("perfective")
    if rest & {"subjunctive-i", "subjunctive-ii"}:
        rest.discard("subjunctive")
    if "participle" in rest:
        rest.discard("gerund")
    names = sorted(rest, key=lambda t: (RANK.get(t, len(ORDER)), t))
    return " ".join({"subjunctive-i": "subjunctive I",
                     "subjunctive-ii": "subjunctive II"}.get(t, t) for t in names)


def inflection(entry, code):
    """All the entry's tables as one line's text, or ""."""
    if code in MISLABELED or (
            code in MISLABELED_VERBS and entry.get("pos") == "verb"):
        return ""
    return (listing(entry, code, [f for f in entry.get("forms", []) if f.get("source")], 2)
            or listing(entry, code, [f for f in entry.get("forms", []) if is_beside(f, entry)], 1))


# What the forms given beside the word itself may be: chevaux, sold, better
BESIDE = {"comparative", "superlative", "past", "present", "participle",
          "genitive", "definite", *PERSONS, *NUMBERS, *SEXES}


def is_beside(form, entry):
    tags = set(form.get("tags", []))
    # a sex alone is another word for a noun: cheval, jument
    return (not form.get("source") and tags and tags <= BESIDE
            and form.get("form") != entry["word"]
            and not (entry.get("pos") == "noun" and tags <= SEXES.keys()))


def listing(entry, code, forms, least):
    word, groups, count = entry["word"], {}, 0
    for form in forms:
        text, tags = form.get("form", ""), form.get("tags", [])
        if (not text or not tags or len(text) > 40
                or text in "-–—" or re.search(r"[\s,;:=\d\t]", text)
                or RARE.intersection(tags)):
            continue
        rest = [t for t in tags
                if t not in PERSONS and t not in NUMBERS and t not in SEXES]
        name = naming(rest, entry, code)
        sexes = "".join(c for t, c in SEXES.items() if t in tags)
        if len(sexes) > 1:
            sexes = ""
        numbers = [c for t, c in NUMBERS.items() if t in tags] or [""]
        for person in [c for t, c in PERSONS.items() if t in tags] or [""]:
            for number in numbers:
                cell = groups.setdefault(name, {}).setdefault(
                    person + number + sexes, [])
                short = ending(word, text)
                if short not in cell and len(cell) < 3:
                    cell.append(short)
                    count += 1
        if count >= MOST_FORMS:
            break
    if count < least:
        return ""
    return "\x1f".join(
        name + "=" + ";".join(f"{key}:{','.join(cell)}" for key, cell in cells.items())
        for name, cells in groups.items())


def entries(name, most):
    url = (f"https://kaikki.org/dictionary/{urllib.parse.quote(name)}/"
           f"kaikki.org-dictionary-{urllib.parse.quote(name.replace(' ', ''))}.jsonl")
    request = urllib.request.Request(url, headers={
        "User-Agent": "bitextual-dictionary/1.0", "Accept-Encoding": "gzip"})
    start = time.time()
    with urllib.request.urlopen(request, timeout=60) as reply:
        source = (gzip.GzipFile(fileobj=reply)
                  if reply.headers.get("Content-Encoding") == "gzip" else reply)
        tail = b""
        while True:
            block = source.read(1 << 20)
            if not block:
                break
            if time.time() - start > most:
                raise SystemExit(f"{name}: too slow, stopped")
            lines = (tail + block).split(b"\n")
            tail = lines.pop()
            for row in lines:
                if row:
                    yield json.loads(row)
        if tail.strip():
            yield json.loads(tail)


def deflate(data):
    packer = zlib.compressobj(9, zlib.DEFLATED, -15)
    return packer.compress(data) + packer.flush()


def others(own, inner, code):
    """What a table knows of a word that has lines of its own: only where these
    are all forms of other words (Russian новыми, given as a form of the noun)."""
    said = [text.split("\t") for text in own if text.split("\t")[1][:1] not in "!#"]
    if any(not base for _, _, base, *_ in said):
        return []
    bases = {printed(base, code) for _, _, base, *_ in said}
    return [text for text in inner if printed(text.split("\t")[2], code) not in bases]


def lines_of(name, most, count):
    """The dictionary's words in order, each with its lines.

    Some languages have tens of millions of forms, so they are sorted on disk, in
    a folder that is removed again, and not kept in memory. A row is: word, 0 for
    an entry or 1 for a form known only from its word's table, line."""
    with tempfile.TemporaryDirectory(dir=os.environ.get("SORT_DIR", ".")) as folder:
        path, ordered = os.path.join(folder, "rows"), os.path.join(folder, "sorted")
        with open(path, "wb") as file:
            for entry in entries(name, most):
                made = line(entry, CODES[name])
                if not made:
                    continue
                word = made[0].encode()
                file.write(b"%b\1%s\1%b\n" % (word, b"0", made[1].encode()))
                kind = made[1].split("\t")[1]
                if shown := examples(entry, CODES[name]):
                    file.write(b"%b\1%s\1%b\n" % (word, b"0", "\t".join(
                        (made[0], "!" + kind, "", shown)).encode()))
                for other in spellings(made[0], CODES[name]):
                    file.write(b"%b\1%s\1%b\n" % (other.encode(), b"1", (
                        other + made[1][len(made[0]):]).encode()))
                if "\t\t" in made[1]:
                    if forms := inflection(entry, CODES[name]):
                        file.write(b"%b\1%s\1%b\n" % (word, b"0", "\t".join(
                            (made[0], "#" + kind, "", forms)).encode()))
                    for form in table(entry, CODES[name]):
                        file.write(b"%b\1%s\1%b\n" % (form.encode(), b"1", "\t".join(
                            (form, kind, made[0], "")).encode()))
        # -s: the lines of one word stay in the order they came
        subprocess.run(["sort", "-s", "-t", "\1", "-k1,1", "-k2,2", "-S", "200M",
                        "--parallel=2", "--compress-program=gzip", "-T", folder,
                        "-o", ordered, path], check=True, env={**os.environ, "LC_ALL": "C"})
        os.remove(path)
        with open(ordered, "rb") as file:
            split = (row.rstrip(b"\n").split(b"\1", 2) for row in file)
            for word, group in itertools.groupby(split, key=lambda row: row[0]):
                own, inner = {}, {}
                for _, form, text in group:
                    if form == b"0":
                        own[text.decode()] = None
                    elif len(inner) < 3:
                        inner[text.decode()] = None
                count["words" if own else "forms"] += 1
                yield word.decode(), "\n".join([*own, *others(own, inner, CODES[name])])


def build(out, name, most):
    count = {"words": 0, "forms": 0}
    parts, index, first, size, buffer = [], [], None, 0, []
    at = 0

    def flush():
        nonlocal at, first, size, buffer
        if not buffer:
            return
        data = deflate("\n".join(buffer).encode())
        parts.append(data)
        index.append([first, at, len(data)])
        at += len(data)
        first, size, buffer = None, 0, []

    # a word's lines stay in one part
    for word, text in lines_of(name, most, count):
        if first is None:
            first = word
        buffer.append(text)
        size += len(text)
        if size >= PART:
            flush()
    flush()
    head = deflate(json.dumps({
        "lang": CODES[name], "name": name,
        "date": datetime.date.today().isoformat(),
        "words": count["words"], "parts": index,
        "tables": ["*"] if CODES[name] in MISLABELED
        else ["Verb"] if CODES[name] in MISLABELED_VERBS else [],
    }, ensure_ascii=False, separators=(",", ":")).encode())
    path = os.path.join(out, f"{CODES[name]}.dict")
    with open(path, "wb") as file:
        file.write(b"BTDICT1\n" + struct.pack("<I", len(head)) + head)
        for data in parts:
            file.write(data)
    print(f"{name}: {count['words']} words, {count['forms']} more forms, {len(parts)} parts, "
          f"{os.path.getsize(path) / 1e6:.1f} MB", flush=True)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    os.makedirs(sys.argv[1], exist_ok=True)
    for language in sys.argv[2:]:
        if language not in CODES:
            raise SystemExit(f"Unknown language: {language}")
        for left in (2, 1, 0):
            try:
                build(sys.argv[1], language, float(os.environ.get("MOST", "900")))
                break
            except (OSError, EOFError, http.client.HTTPException) as problem:
                # the download broke off
                print(f"{language}: {problem}", "trying again" if left else "given up", flush=True)
                time.sleep(20)
