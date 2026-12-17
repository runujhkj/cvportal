#!/usr/bin/env python3
"""Cover letters and an application tracker, all under the gitignored private/applications/.

  letters.py save COMPANY TITLE [LINK]  keep a posting you are weighing: job.toml only, status "saved"
  letters.py new COMPANY TITLE   make private/applications/<company>/<title>/ with job.toml and letter.md
                                 (on a saved posting, adds letter.md and moves it to "drafted")
  letters.py build [FOLDER...]   build each letter.md into <Name>-Cover-Letter.pdf beside it, styled like the resumes
  letters.py list                print the tracker and write private/applications/INDEX.md

Postings are scored against your ranked job conditions in private/applications/conditions.toml
(written with defaults the first time it's needed). In job.toml, `fails` lists the conditions a
posting doesn't meet and `unclear` the ones it doesn't say; its cost is the sum of the failed
conditions' weights plus half the unclear ones'. Lower is better; the tracker sorts by it.

letter.md holds only the body you paste in. The header (name, city, phone, email),
date, company, role line, greeting and sign-off come from job.toml, data/contact.toml
and private/contact.toml.
"""

import os
import re
import subprocess
import sys
import tempfile
import tomllib
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS = Path(os.environ.get("CVPORTAL_APPLICATIONS", ROOT / "private" / "applications"))
PRIVATE_CONTACT = Path(os.environ.get("CVPORTAL_PRIVATE_CONTACT", ROOT / "private" / "contact.toml"))
HTML2PDF = ROOT / "build" / "html2pdf"
CSS = [ROOT / "print" / "resume.css", ROOT / "print" / "letter.css"]
STATUSES = ("saved", "drafted", "applied", "interviewing", "offer", "rejected", "withdrawn")
BODY_MARKER = "<!-- Paste the body of the letter below this line. -->"
CONDITIONS = APPS / "conditions.toml"
CONDITIONS_TEMPLATE = '''# Your conditions for the next job, most important first. Reorder them, change the
# weights, add or drop some: `make applications` reads this file. A posting's job.toml lists
# the ids it fails in `fails` and the ones it doesn't state in `unclear`; its cost is the sum
# of the failed weights plus half the unclear ones. Lower cost is better.

[[condition]]
id = "no-queue"
label = "No customer or ticket queue (work comes from machines, not a stream of people)"
weight = 5

[[condition]]
id = "no-oncall"
label = "No on-call or rotating shifts"
weight = 4

[[condition]]
id = "pay"
label = "Pay that covers Portland (at least what MSU pays now, adjusted for cost of living)"
weight = 3

[[condition]]
id = "remote"
label = "Remote"
weight = 2

# Not scored: postings that need a security clearance are ruled out entirely, so don't
# save them. Add it back as a condition if that ever changes.
'''


def pdf_name():
    return load_toml(ROOT / "data" / "contact.toml").get("file_name", "Cover") + "-Cover-Letter.pdf"

JOB_TEMPLATE = '''# One application. Edit freely; `make applications` reads this file.
company = "{company}"
title = "{title}"
created = {today}
status = "{status}"        # {statuses}
applied = ""              # date you sent it, e.g. "2026-11-10"
resume = ""               # which resume variant you sent: automation, hpc, hardware, logistics
link = "{link}"                 # job posting URL
where = ""                # site or area, e.g. "Hillsboro, on site"
pay = ""                  # as posted, e.g. "$33-61/hr"
have = ""                 # requirements you meet
missing = ""              # requirements you don't, or aren't sure of
fails = []                # your conditions it doesn't meet, by id from conditions.toml, e.g. ["remote", "no-oncall"]
unclear = []              # conditions the posting doesn't say either way
recipient = ""            # a named person, if the posting gives one
greeting = "Dear Hiring Manager,"
letter_date = ""          # date printed on the letter; empty means the day it is built
contact = "location,phone,email"   # fields from data/contact.toml under your name
location = ""             # overrides data/contact.toml's location for this letter only, e.g. "Starkville, MS"
street_address = false    # true adds the street address from private/contact.toml, if a posting asks for it
notes = ""
'''

LETTER_TEMPLATE = f"""<!-- Cover letter body for {{company}}, {{title}}.
The header, date, role line, greeting and sign-off are added when it is built;
write only the paragraphs. Each line is a paragraph unless you use blank lines
between paragraphs, in which case normal Markdown rules apply. -->
{BODY_MARKER}

"""


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "untitled"


def rel(path):
    return path.relative_to(ROOT) if path.is_relative_to(ROOT) else path


def load_toml(path):
    return tomllib.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def jobs():
    return sorted(p.parent for p in APPS.glob("*/*/job.toml"))


def cmd_new(company, title, saved=False, link=""):
    folder = APPS / slug(company) / slug(title)
    job_file = folder / "job.toml"
    if job_file.exists():
        if saved or (folder / "letter.md").exists():
            sys.exit(f"already exists: {rel(folder)}")
        # A saved posting you've decided to apply to: give it a letter and move it on.
        job_file.write_text(re.sub(r'^status = "saved"', 'status = "drafted"', job_file.read_text(), flags=re.M))
    else:
        folder.mkdir(parents=True, exist_ok=True)
        esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
        job_file.write_text(JOB_TEMPLATE.format(
            company=esc(company), title=esc(title), link=esc(link), today=date.today().isoformat(),
            status="saved" if saved else "drafted", statuses=", ".join(STATUSES)))
    if saved:
        print(f"saved {rel(folder)}/job.toml  (fill in where, pay, have, missing; `make letter` when you apply)")
        return
    (folder / "letter.md").write_text(LETTER_TEMPLATE.format(company=company, title=title))
    print(f"created {rel(folder)}/  (paste the letter into letter.md, then: make letters)")


def letter_markdown(folder):
    job = load_toml(folder / "job.toml")
    contact = load_toml(ROOT / "data" / "contact.toml")
    if job.get("location"):
        contact["location"] = job["location"]
    address = load_toml(PRIVATE_CONTACT).get("address", "").strip() if job.get("street_address") else ""
    if "FILL IN" in address:
        address = ""
    if not (folder / "letter.md").exists():
        return None
    raw = (folder / "letter.md").read_text(encoding="utf-8")
    body = raw.split(BODY_MARKER, 1)[-1].strip()
    if not body:
        return None
    if "\n\n" not in body:
        # Pasted text usually separates paragraphs with single line breaks, which
        # Markdown would join into one block; treat each line as a paragraph.
        body = "\n\n".join(line.strip() for line in body.splitlines() if line.strip())
    fields = [f.strip() for f in job.get("contact", "location,phone,email").split(",") if f.strip()]
    contact_line = " · ".join(str(contact[f]) for f in fields if contact.get(f) and f != "address")
    when = job.get("letter_date") or date.today()
    if not isinstance(when, date):
        when = date.fromisoformat(str(when))
    to = [l for l in (job.get("recipient", ""), job.get("company", "")) if l]
    lines = [
        f"# {contact.get('name', '')}", "",
        *( [f"{address}  "] if address else [] ), contact_line, "", "---", "",
        f"{when:%B} {when.day}, {when.year}", "",
        "  \n".join(to), "",
        f"**Re: {job.get('title', '')}**", "",
        job.get("greeting", "Dear Hiring Manager,"), "",
        body, "",
        "Sincerely,", "",
        contact.get("signature", contact.get("name", "")), "",
    ]
    return "\n".join(lines)


def cmd_build(folders):
    if not HTML2PDF.exists():
        sys.exit("build/html2pdf missing: run through `make letters`")
    targets = [Path(f).resolve() for f in folders] if folders else jobs()
    built = 0
    with tempfile.TemporaryDirectory() as tmp:
        for folder in targets:
            md = letter_markdown(folder)
            if md is None:
                if (folder / "letter.md").exists():
                    print(f"skipped {rel(folder)}/ (letter.md has no body yet)")
                continue
            src, html = Path(tmp, "letter.md"), Path(tmp, "letter.html")
            src.write_text(md, encoding="utf-8")
            css = [arg for c in CSS for arg in ("--css", str(c))]
            subprocess.run(["pandoc", str(src), "-o", str(html), "--from", "markdown", "--standalone",
                            "--embed-resources", *css, "-M", "pagetitle=Cover letter"], check=True)
            subprocess.run([str(HTML2PDF), str(html), str(folder / pdf_name()), "0.9", "1"], check=True)
            print(f"built {rel(folder)}/{pdf_name()}")
            built += 1
    cmd_list(quiet=True)
    return built


def conditions():
    if not CONDITIONS.is_file():
        APPS.mkdir(parents=True, exist_ok=True)
        CONDITIONS.write_text(CONDITIONS_TEMPLATE, encoding="utf-8")
    return {c["id"]: c for c in load_toml(CONDITIONS).get("condition", [])}


def cost(job, conds):
    """(cost, misses) for a posting; cost is None if nothing has been scored yet."""
    fails, unclear = job.get("fails", []), job.get("unclear", [])
    if "fails" not in job and "unclear" not in job:
        return None, "-"
    unknown = [c for c in fails + unclear if c not in conds]
    if unknown:
        sys.exit(f"{job.get('company')} / {job.get('title')}: unknown condition ids {unknown} (see {rel(CONDITIONS)})")
    total = sum(conds[c]["weight"] for c in fails) + sum(conds[c]["weight"] for c in unclear) / 2
    misses = ", ".join(fails + [c + "?" for c in unclear]) or "none"
    return total, misses


def cmd_list(quiet=False):
    rows, conds = [], conditions()
    for folder in jobs():
        job = load_toml(folder / "job.toml")
        score, misses = cost(job, conds)
        pdf = folder / pdf_name()
        letter = "yes" if pdf.exists() else ("no" if (folder / "letter.md").exists() else "-")
        rows.append((str(job.get("created", "")), str(job.get("applied", "")) or "-", job.get("status", ""),
                     job.get("company", ""), job.get("title", ""), job.get("pay", "") or "-",
                     ("-" if score is None else f"{score:g}"), misses,
                     job.get("resume", "") or "-", letter, str(folder.relative_to(APPS))))
    rows.sort(key=lambda r: r[0], reverse=True)
    rows.sort(key=lambda r: float("inf") if r[6] == "-" else float(r[6]))  # lowest cost first; unscored last
    header = ("Created", "Applied", "Status", "Company", "Title", "Pay", "Cost", "Misses", "Resume", "Letter", "Folder")
    APPS.mkdir(parents=True, exist_ok=True)
    order = ", ".join(f"{c['id']} ({c['weight']:g})" for c in conds.values())
    md = ["# Applications", "", "Generated by `make applications`; edit each job.toml, not this file.", "",
          f"Cost: weights of the conditions a posting fails, half for unclear ones (`?`). Conditions: {order}.", "",
          "| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    md += ["| " + " | ".join(r) + " |" for r in rows]
    (APPS / "INDEX.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    if quiet:
        return
    if not rows:
        print("No applications yet. Start one with: make letter COMPANY=\"...\" TITLE=\"...\"")
        return
    widths = [max(len(x) for x in col) for col in zip(header, *rows)]
    for row in (header, *rows):
        print("  ".join(x.ljust(w) for x, w in zip(row, widths)).rstrip())
    counts = {s: sum(1 for r in rows if r[2] == s) for s in STATUSES}
    print("\n" + ", ".join(f"{n} {s}" for s, n in counts.items() if n))


def main():
    args = sys.argv[1:]
    if not args or args[0] not in ("save", "new", "build", "list"):
        sys.exit(__doc__)
    if args[0] == "save":
        if len(args) not in (3, 4) or not all(a.strip() for a in args[1:3]):
            sys.exit('usage: make save COMPANY="Company" TITLE="Job title" LINK="https://..."')
        cmd_new(args[1].strip(), args[2].strip(), saved=True, link=(args[3].strip() if len(args) == 4 else ""))
    elif args[0] == "new":
        if len(args) != 3 or not all(a.strip() for a in args[1:]):
            sys.exit('usage: make letter COMPANY="Company" TITLE="Job title"')
        cmd_new(args[1].strip(), args[2].strip())
    elif args[0] == "build":
        cmd_build(args[1:])
    else:
        cmd_list()


if __name__ == "__main__":
    main()
