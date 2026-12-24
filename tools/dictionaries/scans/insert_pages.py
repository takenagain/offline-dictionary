"""Put pages of one scan into another scan of the same book that lacks them.

    python insert_pages.py <folder> <other folder> <out folder> --after 365 --pages 364-365

Both folders hold abbyy.gz and vision.jsonl, see ../sources/scan.py. The pages are numbered as in the PDF that
read_pages.swift read; for the first reading the page with the same words is taken. Later pages move up.
"""
import argparse
import gzip
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sources import scan  # noqa: E402


def raw_pages(path):
    """(text before the page, the page) for every page of the XML file."""
    before, page, inside = [], [], False
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as f:
        for line in f:
            inside = inside or "<page " in line
            (page if inside else before).append(line)
            if "</page>" in line:
                yield "".join(before), "".join(page)
                before, page, inside = [], [], False
    yield "".join(before), ""


def indexes(folder, wanted):
    """{number in the PDF: position in abbyy.gz} for the wanted pages."""
    layout = list(scan._layout(os.path.join(folder, "abbyy.gz")))
    position = {id(columns): i for i, columns in enumerate(layout)}
    readings = list(scan._readings(os.path.join(folder, "vision.jsonl")))
    return {number: position[id(columns)] for number, columns, _ in scan._pairs(layout, readings) if number in wanted}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("other")
    ap.add_argument("out")
    ap.add_argument("--after", type=int, required=True)
    ap.add_argument("--pages", required=True)
    a = ap.parse_args()
    first, last = map(int, a.pages.split("-"))
    wanted = range(first, last + 1)
    at = indexes(a.folder, {a.after})[a.after]
    there = set(indexes(a.other, set(wanted)).values())
    assert len(there) == len(wanted), "a wanted page has no partner in the other reading"
    new = [page for i, (_, page) in enumerate(raw_pages(os.path.join(a.other, "abbyy.gz"))) if i in there]
    with gzip.open(os.path.join(a.out, "abbyy.gz"), "wt", encoding="utf-8", compresslevel=3) as f:
        for i, (before, page) in enumerate(raw_pages(os.path.join(a.folder, "abbyy.gz"))):
            f.write(before + page)
            if i == at:
                f.write("\n" + "\n".join(new) + "\n")
    mine = list(scan._readings(os.path.join(a.folder, "vision.jsonl")))
    others = [r for r in scan._readings(os.path.join(a.other, "vision.jsonl")) if r["page"] in wanted]
    with open(os.path.join(a.out, "vision.jsonl"), "w", encoding="utf-8") as f:
        for r in mine:
            r["page"] += len(wanted) if r["page"] > a.after else 0
        for r in others:
            r["page"] += a.after + 1 - first
        for r in sorted(mine + others, key=lambda r: r["page"]):
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
