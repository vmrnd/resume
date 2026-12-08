#!/usr/bin/env python3
"""
Check the resume for the things that actually break ATS parsers.

Run after build.py:

    python3 scripts/build.py && python3 scripts/check_ats.py

Exit code is 1 if anything is a hard failure, 0 otherwise.
This checks one specific PDF. It cannot emulate every vendor's parser, so it
verifies the properties that all of them depend on: extractable text, real
fonts, no columns or tables, standard headings, ASCII-only content.
"""

import re
import sys
from datetime import date
from pathlib import Path

import build

HERE = Path(__file__).resolve().parent
_args = [a for a in sys.argv[1:] if not a.startswith("--")]
SRC = (build.ROOT / _args[0]) if _args else build.SRC
PDF, HTML, PLAIN = build.paths(SRC)

# Sections ATS vendors reliably recognise. Others are usually still indexed,
# but these are the names that map to fixed fields.
STANDARD_SECTIONS = {
    "SUMMARY", "PROFILE", "OBJECTIVE", "EXPERIENCE", "WORK EXPERIENCE",
    "EMPLOYMENT", "EMPLOYMENT HISTORY", "PROJECTS", "EDUCATION", "SKILLS",
    "TECHNICAL SKILLS", "CERTIFICATIONS", "AWARDS", "PUBLICATIONS",
    "LANGUAGES", "VOLUNTEER", "INTERESTS",
}

# Common product names written so a keyword search will miss them.
TECH_SPELLING = {
    "Nest js": "NestJS",
    "Nest.js ": "NestJS",
    "Node js": "Node.js",
    "Next js": "Next.js",
    "React js": "React",
    "Javascript": "JavaScript",
    "Typescript": "TypeScript",
    "Github": "GitHub",
    "Postgres ": "PostgreSQL",
}

MONTHS = {
    m: i + 1
    for i, m in enumerate(
        ["jan", "feb", "mar", "apr", "may", "jun",
         "jul", "aug", "sep", "oct", "nov", "dec"]
    )
}

results = []


def check(status, name, detail=""):
    results.append((status, name, detail))


def parse_point(text):
    """'Sep 2025' -> (2025, 9); '2026' -> (2026, 1); 'Present' -> today."""
    text = text.strip()
    if text.lower().startswith("present"):
        today = date.today()
        return (today.year, today.month)
    m = re.match(r"^([A-Za-z]{3})[a-z]*\s+(\d{4})$", text)
    if m and m.group(1).lower() in MONTHS:
        return (int(m.group(2)), MONTHS[m.group(1).lower()])
    m = re.match(r"^(\d{4})$", text)
    if m:
        return (int(m.group(1)), 1)
    return None


def check_source(src, doc):
    if re.search(r"[^\x00-\x7f]", src):
        bad = sorted({c for c in src if ord(c) > 127})
        check("WARN", "Non-ASCII characters in source",
              f"{len(bad)} distinct: {' '.join(repr(c) for c in bad)}")
    else:
        check("OK", "ASCII-only source", "no smart quotes, dashes or arrows")

    if "\t" in src:
        check("WARN", "Tab characters present", "replace with spaces")
    else:
        check("OK", "No tab characters")

    headings = [s["title"] for s in doc["sections"]]
    odd = [h for h in headings if h.upper() not in STANDARD_SECTIONS]
    if odd:
        check("WARN", "Non-standard section headings", ", ".join(odd))
    else:
        check("OK", "Section headings are standard", ", ".join(headings))

    contact = doc["contact"]
    missing = []
    if not re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", contact):
        missing.append("email")
    if not re.search(r"\+?\d[\d\s()-]{7,}", contact):
        missing.append("phone")
    if not re.search(r"(https?://|www\.|\.com|\.io|linkedin\.com|github\.com)", contact):
        missing.append("link")
    if missing:
        check("FAIL", "Contact line incomplete", "missing: " + ", ".join(missing))
    else:
        check("OK", "Contact line has email, phone and link")

    undated, backwards, future = [], [], []
    today = date.today()
    for section in doc["sections"]:
        for entry in section["entries"]:
            if not entry["dates"]:
                undated.append(entry["head"])
                continue
            parts = [p.strip() for p in re.split(r"\s+-\s+", entry["dates"])]
            points = [parse_point(p) for p in parts]
            points = [p for p in points if p]
            if len(points) == 2 and points[0] > points[1]:
                backwards.append(f'{entry["head"]} ({entry["dates"]})')
            if points and points[0] > (today.year, today.month):
                future.append(f'{entry["head"]} ({entry["dates"]})')

    if undated:
        check("WARN", "Entries with no date", "; ".join(undated))
    else:
        check("OK", "Every entry is dated")
    if backwards:
        check("WARN", "Date range ends before it starts", "; ".join(backwards))
    if future:
        check("WARN", "Start date is in the future", "; ".join(future))

    long_bullets = []
    for section in doc["sections"]:
        for entry in section["entries"]:
            for bullet in entry["bullets"]:
                if len(bullet) > 240:
                    long_bullets.append(f'{entry["head"]}: {len(bullet)} chars')
    if long_bullets:
        check("WARN", "Very long bullets", "; ".join(long_bullets))
    else:
        check("OK", "Bullet lengths are reasonable")

    for bad, good in TECH_SPELLING.items():
        if bad.lower() in src.lower() and bad.lower() not in good.lower():
            check("WARN", f"Spelling: '{bad.strip()}'", f"write '{good}' for keyword matching")

    # Mixed UK/US spelling splits keyword matching against US job descriptions.
    if re.search(r"organis", src, re.I) and re.search(r"organiz", src, re.I):
        check("WARN", "Mixed 'organis-' / 'organiz-' spellings",
              "pick one; most tech job descriptions use 'organize'")


def check_html():
    text = HTML.read_text(encoding="utf-8")
    problems = []
    for pattern, label in [
        (r"<table", "table layout"),
        (r"<img", "image"),
        (r"column-count", "multi-column"),
        (r"grid-template-columns", "grid layout"),
        (r"<header", "header wrapper"),
        (r"<footer", "footer wrapper"),
        (r"::before", "generated content"),
    ]:
        if re.search(pattern, text, re.I):
            problems.append(label)
    if problems:
        check("FAIL", "HTML uses ATS-hostile constructs", ", ".join(problems))
    else:
        check("OK", "HTML is a single flow, no tables/columns/images")


def check_pdf():
    if not PDF.exists():
        check("FAIL", "PDF missing", "run build.py")
        return
    raw = PDF.read_bytes()

    counts = [int(c) for c in re.findall(rb"/Count\s+(\d+)", raw)]
    pages = max(counts) if counts else None
    if pages is None:
        check("WARN", "Could not read page count")
    elif pages > 2:
        check("WARN", "PDF is long", f"{pages} pages")
    else:
        check("OK", "Page count", str(pages))

    if re.search(rb"/ToUnicode", raw):
        n = len(re.findall(rb"/ToUnicode", raw))
        check("OK", "Text is extractable", f"{n} ToUnicode maps")
    else:
        check("FAIL", "No ToUnicode maps",
              "text may extract as gibberish")

    if re.search(rb"/FontFile", raw):
        n = len(re.findall(rb"/FontFile", raw))
        check("OK", "Fonts embedded", f"{n} font files")
    else:
        check("FAIL", "No embedded fonts",
              "text may be outlined and unreadable to parsers")

    images = len(re.findall(rb"/Subtype\s*/Image", raw))
    if images:
        check("WARN", "PDF contains images", f"{images} image objects")
    else:
        check("OK", "No images", "all content is real text")


def main():
    src = SRC.read_text(encoding="utf-8")
    doc = build.parse(src)

    check_source(src, doc)
    check_html()
    check_pdf()

    width = max(len(name) for _, name, _ in results)
    print()
    for status, name, detail in results:
        mark = {"OK": "  OK  ", "WARN": " WARN ", "FAIL": " FAIL "}[status]
        print(f"[{mark}] {name.ljust(width)}  {detail}")

    fails = sum(1 for s, _, _ in results if s == "FAIL")
    warns = sum(1 for s, _, _ in results if s == "WARN")
    print(f"\n{fails} failure(s), {warns} warning(s)\n")

    if PLAIN.exists():
        print("Reading order a parser sees (first lines of "
              f"{PLAIN.name}):\n")
        for line in PLAIN.read_text(encoding="utf-8").splitlines()[:10]:
            print(f"    {line}")

    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
