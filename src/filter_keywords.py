# filter_keywords.py
#
# one or more years of the leipzig corpus -> one csv per year with every sentence
# that mentions a facility keyword and/or one of the three places, plus source info.
#
# run it:
#   python src/filter_keywords.py --years 2011
#   python src/filter_keywords.py --years 2011 2022 2025
#
# makes (in output/):
#   filteredkeywords_<year>.csv   one row per matching sentence, with source url + date
#   summary_by_year.csv           one row per year with the counts (gets updated, not overwritten)
#
# changes from the last version (from the 11/19 meeting):
#   - uses alice's facility list (regex that is more capacious: stems + compounds)
#   - sources (id, url, date) are in the csv
#   - two columns show the KEYWORD that matched (e.g. "kernkraftwerk"), not the
#     exact word in the sentence, so grammar/endings don't change what shows up
#   - sentences WITHOUT a place are kept too (hit_type = facility_only) so the team
#     can look at whether they are relevant

import argparse
import csv
import glob
import os
import re
from collections import Counter, defaultdict

from fetch_corpus import build_corpus_id, DATA_DIR

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "output")

# columns in the leipzig files (start at 0). run find_hits.py --peek if unsure
INV_SO_SOURCE_COL = 0
INV_SO_SENTENCE_COL = 1
SOURCES_ID_COL = 0
SOURCES_URL_COL = 1
SOURCES_DATE_COL = 2

# ---------------------------------------------------------------
# keyword lists. every regex is compared against the sentence text
# ---------------------------------------------------------------

# the \w* at the start/end is what makes them "capacious": it lets the keyword be
# part of a longer German compound word (Kernkraftwerker, Atomkraftgegner, ...)
# all of these are matched case-insensitively EXCEPT waa (see below)
FACILITIES = {
    "kernkraftwerk": re.compile(r"\w*kernkraft\w*", re.I),
    "atomkraftwerk": re.compile(r"\w*atom\w*", re.I),
    # \w makes it match both "Brüter" and "Bruter" (no need for two versions)
    "schneller bruter": re.compile(r"schnelle\w* br\wter", re.I),
    "wiederaufarbeitungsanlage": re.compile(r"\w*wiederauf\w*anlag\w*", re.I),
    # the list from the supervisor had plain "waa" which also matches Waage, Waadt,
    # Akwaaba. so here it is only the capitalized acronym as its own word.
    # (to go back to the supervisor's version use re.compile(r"waa", re.I))
    "waa": re.compile(r"\bWAA\b"),
}

PLACES = {
    "wackersdorf": re.compile(r"\bwackersdorf\w*", re.I),
    "wyhl": re.compile(r"\bwyhl\w*", re.I),
    # \b at the end so Kalkara (malta) doesn't count, (er) for "Kalkarer"
    "kalkar": re.compile(r"\bkalkar(er)?\b", re.I),
}

# words that look like a place/keyword but are something else. if a sentence matches
# one of these for that name, that name is ignored for the sentence.
# fill in as you find false positives, example:
#   "wyhl": [re.compile(r"...", re.I)],
EXCLUDE = {
    "places": {},
    "facilities": {},
}


def find_file(folder, ending):
    found = glob.glob(os.path.join(folder, "**", "*" + ending), recursive=True)
    if not found:
        print("couldn't find a file ending in " + ending + " in " + folder)
        raise SystemExit(1)
    return found[0]


def match_names(patterns, excludes, text):
    # names of every pattern that matches (minus the excluded ones)
    found = []
    for name, pattern in patterns.items():
        if not pattern.search(text):
            continue
        if any(ex.search(text) for ex in excludes.get(name, [])):
            continue
        found.append(name)
    return found


def read_sources(folder):
    sentence_to_source = {}
    with open(find_file(folder, "-inv_so.txt"), encoding="utf-8", errors="replace") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) > max(INV_SO_SOURCE_COL, INV_SO_SENTENCE_COL):
                sentence_to_source[p[INV_SO_SENTENCE_COL]] = p[INV_SO_SOURCE_COL]

    source_info = {}
    with open(find_file(folder, "-sources.txt"), encoding="utf-8", errors="replace") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) > max(SOURCES_ID_COL, SOURCES_URL_COL, SOURCES_DATE_COL):
                source_info[p[SOURCES_ID_COL]] = (p[SOURCES_URL_COL], p[SOURCES_DATE_COL])
    return sentence_to_source, source_info


def run_year(year, lang, source, size):
    corpus_id = build_corpus_id(lang, source, year, size)
    folder = os.path.join(DATA_DIR, corpus_id)
    if not os.path.isdir(folder):
        print("\nno data for " + corpus_id + " -> run: python src/fetch_corpus.py --year " + str(year))
        print("(if that year doesn't exist on the leipzig site, it can't be done)")
        return None

    sentence_to_source, source_info = read_sources(folder)

    rows = []                          # one entry per matching sentence
    source_has_place = defaultdict(set)
    total = 0

    with open(find_file(folder, "-sentences.txt"), encoding="utf-8", errors="replace") as f:
        for line in f:
            total += 1
            parts = line.rstrip("\n").split("\t", 1)
            if len(parts) != 2:
                continue
            sid, text = parts
            places = match_names(PLACES, EXCLUDE["places"], text)
            facilities = match_names(FACILITIES, EXCLUDE["facilities"], text)
            if not places and not facilities:
                continue
            src = sentence_to_source.get(sid, "nosource_" + sid)
            source_has_place[src].update(places)
            rows.append((sid, src, text, places, facilities))

    counts = Counter()
    facility_counts = Counter()
    place_counts = Counter()

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    path = os.path.join(OUTPUT_DIR, "filteredkeywords_" + str(year) + ".csv")
    with open(path, "w", encoding="utf-8", newline="") as out:
        w = csv.writer(out)
        w.writerow(["year", "hit_type", "places", "facility_keywords", "sentence_id",
                    "source_id", "source_date", "source_url",
                    "place_elsewhere_in_source", "sentence_text"])
        for sid, src, text, places, facilities in rows:
            if places and facilities:
                hit_type = "place_and_facility"
            elif facilities:
                hit_type = "facility_only"
            else:
                hit_type = "place_only"
            counts[hit_type] += 1
            for n in facilities:
                facility_counts[n] += 1
            for n in places:
                place_counts[n] += 1

            url, date = source_info.get(src, ("", ""))
            # for facility_only sentences: does another sentence from the same source
            # name a place? (helps decide if it is relevant)
            elsewhere = "; ".join(sorted(source_has_place[src])) if hit_type == "facility_only" else ""
            w.writerow([year, hit_type, "; ".join(places), "; ".join(facilities), sid,
                        src, date, url, elsewhere, text])

    print("\n" + str(year) + ": scanned " + str(total) + " sentences -> " + path)
    for k in ["place_and_facility", "facility_only", "place_only"]:
        print("   " + k + ": " + str(counts[k]))
    print("   by facility keyword: " + str(dict(facility_counts)))
    print("   by place:            " + str(dict(place_counts)))

    return {
        "year": year,
        "sentences_scanned": total,
        "place_and_facility": counts["place_and_facility"],
        "facility_only": counts["facility_only"],
        "place_only": counts["place_only"],
        **{"fac_" + n: facility_counts[n] for n in FACILITIES},
        **{"place_" + n: place_counts[n] for n in PLACES},
    }


def update_summary(new_rows):
    # keeps rows from earlier runs, replaces the year if it was run again
    path = os.path.join(OUTPUT_DIR, "summary_by_year.csv")
    fields = (["year", "sentences_scanned", "place_and_facility", "facility_only", "place_only"]
              + ["fac_" + n for n in FACILITIES] + ["place_" + n for n in PLACES])
    old = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                old[row["year"]] = row
    for r in new_rows:
        old[str(r["year"])] = r
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, restval="")
        w.writeheader()
        for y in sorted(old):
            w.writerow(old[y])
    print("\nsummary updated: " + path)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--years", nargs="+", required=True, help="e.g. --years 2011 2022")
    parser.add_argument("--lang", default="deu")
    parser.add_argument("--source", default="news")
    parser.add_argument("--size", default="1M")
    args = parser.parse_args()

    results = []
    for y in args.years:
        r = run_year(y, args.lang, args.source, args.size)
        if r:
            results.append(r)
    if results:
        update_summary(results)


if __name__ == "__main__":
    main()
