#!/usr/bin/env python3
"""
Build an ATS-friendly resume from resume.txt.

resume.txt is the single source of truth. This script generates:
  resume.html            - print layout (overwritten on every run; do not edit)
  Vinit-Miranda-Resume.pdf - the deliverable
  resume-plain.txt       - same content, markup stripped, for pasting into ATS forms

Usage:
    python3 scripts/build.py            # html + pdf + plain text
    python3 scripts/build.py --no-pdf   # html + plain text only (no Chrome needed)

Format of resume.txt
--------------------
    # Full Name
    Contact line, pipes allowed

    ## SECTION NAME

    ### Organisation, City | Role | Dates
    - bullet
    - bullet

Rules:
  * "## " starts a section, "### " starts an entry, "- " starts a bullet.
  * An entry's fields are split on " | ". If the last field contains a year or
    the word "Present", it is treated as the date range; otherwise the entry has
    no dates and the fields are organisation then role.
  * Any other non-blank line inside a section is a paragraph (summary text).
  * A line like "Label: value" inside SKILLS is rendered with a bold label,
    where Label is at most 28 characters and contains only letters, spaces,
    "&" or "/".
  * Order of sections and entries is exactly the order in the file.

Chrome is used for PDF export (override with the CHROME environment variable).
"""

import html
import os
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent      # scripts/
ROOT = HERE.parent                           # project root
OUT_DIR = ROOT / "output"
SRC = ROOT / "resume.txt"


def paths(src_path):
    """Output paths for a source file. resume.txt keeps the original names."""
    stem = Path(src_path).stem
    suffix = ""
    if stem.lower().startswith("resume"):
        suffix = stem[6:].strip("-_")
    if suffix:
        nice = "-".join(p if p.isupper() else p.capitalize() for p in suffix.split("-"))
        return (
            OUT_DIR / f"Vinit-Miranda-{nice}.pdf",
            OUT_DIR / f"{stem}.html",
            OUT_DIR / f"{stem}-plain.txt",
        )
    return (
        OUT_DIR / "Vinit-Miranda-Resume.pdf",
        OUT_DIR / "resume.html",
        OUT_DIR / "resume-plain.txt",
    )


OUT_PDF, OUT_HTML, OUT_PLAIN = paths(SRC)

CHROME = os.environ.get(
    "CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
)

DATE_RE = re.compile(r"\b(?:19|20)\d{2}\b|Present", re.IGNORECASE)
LABEL_RE = re.compile(r"^([A-Za-z][A-Za-z &/]{0,28}):\s+(\S.*)$")

CSS = """
  @page {
    size: A4;
    margin: 8mm 13mm;
  }

  html, body {
    margin: 0;
    padding: 0;
  }

  body {
    font-family: Arial, Helvetica, sans-serif;
    font-size: 9pt;
    line-height: 1.28;
    color: #111;
  }

  .name {
    font-size: 17pt;
    font-weight: 700;
    margin: 0 0 2pt 0;
  }

  .contact {
    font-size: 8pt;
    color: #444;
    margin: 0 0 8pt 0;
  }

  h2 {
    font-size: 8pt;
    font-weight: 700;
    color: #111;
    border-bottom: 0.6pt solid #999;
    padding-bottom: 1.5pt;
    margin: 5pt 0 3pt 0;
  }

  h2:first-of-type {
    margin-top: 0;
  }

  p {
    margin: 0 0 4pt 0;
  }

  .summary {
    margin-bottom: 2pt;
  }

  .job {
    margin: 0 0 4pt 0;
    page-break-inside: avoid;
  }

  .job-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10pt;
    margin-bottom: 1pt;
  }

  .company {
    font-weight: 700;
  }

  .dates {
    font-size: 8.5pt;
    color: #444;
    white-space: nowrap;
  }

  .title {
    font-style: italic;
    color: #333;
    margin: 0 0 2.5pt 0;
  }

  ul {
    margin: 0;
    padding-left: 12pt;
  }

  li {
    margin-bottom: 1.2pt;
  }

  .skill {
    margin: 0 0 1.5pt 0;
  }

  .edu {
    margin: 0 0 3pt 0;
  }

  .edu-head {
    display: flex;
    justify-content: space-between;
    align-items: baseline;
    gap: 10pt;
  }

  .school {
    font-weight: 700;
  }

  .degree {
    color: #333;
  }
"""


def esc(text):
    return html.escape(text, quote=False)


def parse(text):
    doc = {"name": "", "contact": "", "sections": []}
    section = None
    entry = None

    for raw in text.splitlines():
        line = raw.rstrip()

        if not line.strip():
            continue

        if line.startswith("# "):
            doc["name"] = line[2:].strip()
            continue

        if line.startswith("## "):
            section = {"title": line[3:].strip(), "entries": [], "paras": []}
            doc["sections"].append(section)
            entry = None
            continue

        if line.startswith("### "):
            if section is None:
                raise SystemExit("Entry found before any '## SECTION' heading.")
            fields = [f.strip() for f in line[4:].split("|")]
            dates = None
            if len(fields) > 1 and DATE_RE.search(fields[-1]):
                dates = fields.pop()
            head = fields[0]
            role = fields[1] if len(fields) > 1 else None
            entry = {"head": head, "role": role, "dates": dates, "bullets": []}
            section["entries"].append(entry)
            continue

        if line.startswith("- "):
            if entry is None:
                raise SystemExit(f"Bullet outside an entry: {line!r}")
            entry["bullets"].append(line[2:].strip())
            continue

        if section is None:
            # Preamble line (the contact line) is picked up separately.
            continue

        if entry is not None and entry["bullets"]:
            # Wrapped continuation of the previous bullet.
            entry["bullets"][-1] += " " + line.strip()
            continue

        if entry is not None and not entry["bullets"]:
            # A prose line directly under an entry heading is unlikely; treat as bullet.
            entry["bullets"].append(line.strip())
            continue

        section["paras"].append(line.strip())

    # Second line of the file (before any section) is the contact line.
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) > 1 and not lines[1].startswith("#"):
        doc["contact"] = lines[1]

    return doc


def render_html(doc):
    out = []
    out.append("<!DOCTYPE html>")
    out.append('<html lang="en">')
    out.append("<head>")
    out.append('<meta charset="utf-8">')
    out.append(f"<title>{esc(doc['name'])} - Resume</title>")
    out.append("<style>")
    out.append(CSS.strip("\n"))
    out.append("</style>")
    out.append("</head>")
    out.append("<body>")
    out.append("")
    out.append(f'  <div class="name">{esc(doc["name"])}</div>')
    out.append(f'  <div class="contact">{esc(doc["contact"])}</div>')

    for section in doc["sections"]:
        out.append("")
        out.append(f"  <h2>{esc(section['title'])}</h2>")

        for para in section["paras"]:
            m = LABEL_RE.match(para)
            if m and section["title"].upper() == "SKILLS":
                out.append(
                    f'  <p class="skill"><strong>{esc(m.group(1))}:</strong> '
                    f"{esc(m.group(2))}</p>"
                )
            elif section["title"].upper() == "SUMMARY":
                out.append(f'  <p class="summary">{esc(para)}</p>')
            else:
                out.append(f"  <p>{esc(para)}</p>")

        is_edu = section["title"].upper() == "EDUCATION"
        for entry in section["entries"]:
            cls = "edu" if is_edu else "job"
            head_cls = "edu-head" if is_edu else "job-head"
            name_cls = "school" if is_edu else "company"
            role_cls = "degree" if is_edu else "title"

            out.append('  <div class="%s">' % cls)
            out.append('    <div class="%s">' % head_cls)
            out.append(
                '      <span class="%s">%s</span>' % (name_cls, esc(entry["head"]))
            )
            if entry["dates"]:
                out.append(
                    '      <span class="dates">%s</span>' % esc(entry["dates"])
                )
            out.append("    </div>")
            if entry["role"]:
                out.append(
                    '    <div class="%s">%s</div>' % (role_cls, esc(entry["role"]))
                )
            if entry["bullets"]:
                out.append("    <ul>")
                for bullet in entry["bullets"]:
                    out.append("      <li>%s</li>" % esc(bullet))
                out.append("    </ul>")
            out.append("  </div>")

    out.append("")
    out.append("</body>")
    out.append("</html>")
    return "\n".join(out) + "\n"


def render_plain(doc):
    out = [doc["name"], doc["contact"], ""]
    for section in doc["sections"]:
        out.append(section["title"])
        for para in section["paras"]:
            out.append(para)
        for entry in section["entries"]:
            out.append("")
            out.append(entry["head"])
            if entry["role"] and entry["dates"]:
                out.append(f"{entry['role']} | {entry['dates']}")
            elif entry["role"]:
                out.append(entry["role"])
            elif entry["dates"]:
                out.append(entry["dates"])
            for bullet in entry["bullets"]:
                out.append(f"- {bullet}")
        out.append("")
    return "\n".join(out).rstrip() + "\n"


def build_pdf(html_path, pdf_path):
    if not Path(CHROME).exists():
        print(f"! Chrome not found at {CHROME}; skipping PDF.", file=sys.stderr)
        return False
    subprocess.run(
        [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-pdf-header-footer",
            f"--print-to-pdf={pdf_path}",
            html_path.as_uri(),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True


def page_count(pdf_path):
    """Page count straight from the PDF bytes (metadata caches go stale)."""
    counts = re.findall(rb"/Count\s+(\d+)", pdf_path.read_bytes())
    return max(int(c) for c in counts) if counts else None


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src = (ROOT / args[0]) if args else SRC
    if not src.exists():
        raise SystemExit(f"Missing source file: {src}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pdf, html, plain = paths(src)

    doc = parse(src.read_text(encoding="utf-8"))
    if not doc["name"]:
        raise SystemExit(f"{src.name} must start with '# Your Name'.")

    html.write_text(
        f"<!-- generated by build.py from {src.name}: edit {src.name}, not this file -->\n"
        + render_html(doc),
        encoding="utf-8",
    )
    plain.write_text(render_plain(doc), encoding="utf-8")
    print(f"wrote {html.name}")
    print(f"wrote {plain.name}")

    if "--no-pdf" not in sys.argv:
        if build_pdf(html, pdf):
            print(f"wrote {pdf.name}")
            pages = page_count(pdf)
            if pages is None:
                print("  (could not determine page count)")
            elif pages > 1:
                print(
                    f"! {pages} pages: content no longer fits one page."
                    " Trim a bullet or tighten the CSS.",
                    file=sys.stderr,
                )
            else:
                print("  one page")


if __name__ == "__main__":
    main()
