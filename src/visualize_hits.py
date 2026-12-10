# visualize_hits.py
#
# makes charts from output/summary_by_year.csv (made by filter_keywords.py)
#
# run it:  python src/visualize_hits.py
#
# makes (in output/):
#   chart_places_by_year.png      sentences per place (Wackersdorf, Wyhl, Kalkar) per year
#   chart_facilities_by_year.png  sentences per facility keyword per year
#   chart_hit_types_by_year.png   place_and_facility / facility_only / place_only per year

import csv
import os

import matplotlib
matplotlib.use("Agg")   # saves the pictures without opening a window
import matplotlib.pyplot as plt

BASE_DIR = os.path.dirname(__file__)
OUTPUT_DIR = os.path.join(BASE_DIR, "..", "output")
SUMMARY = os.path.join(OUTPUT_DIR, "summary_by_year.csv")

PLACES = ["wackersdorf", "wyhl", "kalkar"]
FACILITIES = ["kernkraftwerk", "atomkraftwerk", "schneller bruter",
              "wiederaufarbeitungsanlage", "waa"]
HIT_TYPES = ["place_and_facility", "facility_only", "place_only"]


def read_summary():
    if not os.path.exists(SUMMARY):
        print("couldn't find " + SUMMARY)
        print("run filter_keywords.py first, e.g. python src/filter_keywords.py --years 2010 2011 2022")
        raise SystemExit(1)
    with open(SUMMARY, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    rows.sort(key=lambda r: int(r["year"]))
    return rows


def grouped_bars(rows, prefix, names, title, ylabel, filename):
    years = [r["year"] for r in rows]
    n = len(names)
    width = 0.8 / n
    plt.figure(figsize=(10, 6))
    for i, name in enumerate(names):
        values = [int(r.get(prefix + name) or 0) for r in rows]
        positions = [x + i * width - 0.4 + width / 2 for x in range(len(years))]
        plt.bar(positions, values, width=width, label=name)
    plt.xticks(range(len(years)), years)
    plt.xlabel("Corpus year")
    plt.ylabel(ylabel)
    plt.title(title)
    plt.legend()
    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, filename)
    plt.savefig(path, dpi=300)
    plt.close()
    print("saved " + path)


def stacked_bars(rows, filename):
    years = [r["year"] for r in rows]
    bottoms = [0] * len(rows)
    plt.figure(figsize=(10, 6))
    for name in HIT_TYPES:
        values = [int(r.get(name) or 0) for r in rows]
        plt.bar(years, values, bottom=bottoms, label=name)
        bottoms = [b + v for b, v in zip(bottoms, values)]
    plt.xlabel("Corpus year")
    plt.ylabel("Number of matching sentences")
    plt.title("Matching sentences by type (German news, 1M-sentence corpus per year)")
    plt.legend()
    plt.tight_layout()
    path = os.path.join(OUTPUT_DIR, filename)
    plt.savefig(path, dpi=300)
    plt.close()
    print("saved " + path)


def main():
    rows = read_summary()
    print("years found: " + ", ".join(r["year"] for r in rows))
    grouped_bars(rows, "place_", PLACES,
                 "Sentences mentioning each site, by year (German news)",
                 "Number of sentences", "chart_places_by_year.png")
    grouped_bars(rows, "fac_", FACILITIES,
                 "Sentences with each facility keyword, by year (German news)",
                 "Number of sentences", "chart_facilities_by_year.png")
    stacked_bars(rows, "chart_hit_types_by_year.png")


if __name__ == "__main__":
    main()