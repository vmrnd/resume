# AGENTS.md

## Goal

One deliverable: an ATS-friendly one-page resume for **Vinit Miranda**, supporting
applications to **research assistant roles** and an **MPhil at HKU** (i-School), with
CityU School of Creative Media as a parallel track.

## Layout

```
Resume.pdf                  original, untouched - do not edit
Research Proposal.pdf       user's own document - leave alone
resume.txt                  SOURCE OF TRUTH - edit this only
AGENTS.md                   this file
scripts/build.py            resume.txt -> output/*
scripts/check_ats.py        validates the above; exit 1 on failure
output/Vinit-Miranda-Resume.pdf    generated - the deliverable
output/resume.html                 generated
output/resume-plain.txt            generated (paste-ready for ATS forms)
```

## Workflow

```sh
cd ~/dev/resume
python3 scripts/build.py      # prints "one page" or a warning if it spills to two
python3 scripts/check_ats.py  # 0 failures / 0 warnings is the target
```

Chrome is required for the PDF (`CHROME=/path/to/chrome` to override;
`--no-pdf` to skip). Never edit `output/resume.html` — it is overwritten on
every build. Run the scripts from the project root; they resolve paths from
their own location, so the working directory does not matter.

## resume.txt format

- `# Name`, then a contact line
- `## SECTION` — headings must be standard: SUMMARY, EXPERIENCE, PROJECTS, EDUCATION, SKILLS, LANGUAGES
- `### Organisation | Role | Dates` — the date field is detected, not positional;
  omit the role and `### Name | 2022 - 2025` still works
- `- bullet`
- `Key: value` inside SKILLS renders a bold label

## Hard rules

- **One page.** The build warns; treat two pages as a failure.
- **ASCII only.** No smart quotes, en/em dashes, arrows. The checker enforces this.
- **US spelling** throughout (organize, not organise).
- No tables, columns, images or header/footer wrappers — single text flow.
- Never invent metrics, dates or claims. Ask the user.

## Who this is

Software engineer and musician in Hong Kong. BEng Computer Science, HKU (2015–2019);
seven years building production systems (Morgan Stanley, Troops, The Matcher, Kiremico).
Builds **tactile music controllers** — OrthoPlay, a macropad for music classrooms, in
Max/MSP + RNBO — plus audio-reactive visuals in TouchDesigner. Currently Technical Lead
at Kiremico (live music video platform, festivals at the Fringe Club, open mics Shenzhen).
Highest degree is a bachelor's, which is why the MPhil route is the target.

## Known open items

- Summary has a grammatical fragment: "As a music technologist: build…" — user's own
  wording, flagged but not changed.
- CV shows `vinitmiranda@gmail.com`; application emails were sent from
  `vmiranda@connect.hku.hk`. User's choice to keep Gmail as the durable contact.
- OrthoPlay start date (Oct 2026) makes it one month old, same as Footstats (Jul 2026).
- MPhil vs 4-year PhD at HKU i-School is unresolved; CityU SCM supervisor replies
  indicated MPhil is the right framing there.

## Tone for anything drafted

Crisp, no fluff, no flattery. Claim then evidence. Short sentences. No em dashes in
email subjects.
