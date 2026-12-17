# CV Portal

Jack Hannon's job-hunting workbench. It holds three things:

- **A public site.** A Hugo portfolio of resumes, project pages, and about, now and contact
  pages, deployed to GitHub Pages at https://runujhkj.github.io/cvportal/.
- **Private paperwork.** Every resume variant and cover letter as PDFs, and a tracker for
  the jobs you're applying to.
- **Fact-checking tools.** Scripts that read your other repos so the site and resumes
  describe what's actually there, plus self-tests for the claims on your resumes.

Run `make` (or `make help`) for this list in the terminal.

## What It Does

| Task | Command | Writes |
|---|---|---|
| Edit project pages, resumes and self-tests in the browser | `make studio` | `content/projects/*.md`, `private/resumes/library.toml` |
| Preview the site locally | `make serve` | nothing (http://localhost:1313/cvportal/) |
| Compose every resume's Markdown from the library | `make compose` | `content/resume*/_index.md`, `private/resumes/<variant>/resume.md` |
| Build every resume PDF | `make resumes` | `static/resume/<variant>/`, `private/resumes/<variant>/` |
| Build resume PDFs with your postal address, for sending | `make share-resumes` | `private/share/<variant>/` |
| Save a job posting you're weighing | `make save COMPANY=… TITLE=… LINK=…` | `private/applications/<company>/<title>/job.toml` |
| Start a cover letter | `make letter COMPANY=… TITLE=…` | the same folder, with `letter.md` |
| Build every cover letter PDF | `make letters` | `<Name>-Cover-Letter.pdf` beside each `letter.md` |
| Show the application tracker | `make applications` | `private/applications/INDEX.md` |
| Find repos with no project page, or whose page has fallen behind | `make scan` | nothing (prints a report) |
| Collect facts about every repo | `make facts` | `facts/` |
| Refresh the data the site shows (last-active dates, vplan tunnel chart) | `make site-data` | `data/*.json` |
| Check the Forgejo token | `make forgejo-check` | nothing |
| Publish the site | push `main` | GitHub Pages, via CI |

Everything under `private/` and `facts/` stays on this Mac: none of it is tracked or published.
The sections below cover each task in detail.

## Requirements
- Hugo 0.168.0, the version CI pins in `.github/workflows/hugo.yml`.
- Pandoc, and the Swift toolchain from Xcode's command line tools (PDFs are printed with the system WebKit; macOS only).
- For the project tooling: Python 3.11+, and a Forgejo token (see Collecting Project Facts).

## Layout
Everything in the repo, and what writes it. Folders marked *ignored* are local only.

| Path | What it holds | Written by |
|---|---|---|
| `content/` | Site pages in Markdown. `content/resume*/_index.md` are the public resumes; their `resume_variant` front matter names the PDF built from them. | you |
| `layouts/` | Hugo templates (`_default/` for every page kind, `projects/list.html` for the project grid, `index.html` for the home page), `partials/`, and `shortcodes/` (`contact`, `photocard`, `photogrid`, `tunnel-chart`). | you |
| `static/` | Served as-is: `css/style.css`, `img/` (project media goes in `img/projects/<page-name>/`), and `resume/<variant>/<file_name>-Resume.pdf`. | you; `make resumes` writes the PDFs |
| `data/` | `contact.toml` (contact details; the one place to change them), `project_activity.json` and `vplan_tunnel.json` (public site data). | you; `make site-data` writes the two JSON files |
| `print/` | The PDF look and printer: `resume.css`, `letter.css` (layered on it for cover letters), `html2pdf.swift`. Not published. | you |
| `scripts/` | `studio.py` and `studio.html` (the editor), `resume_compose.py` (resume library), `frontmatter.py` (page front matter), `build_resumes.sh` and `expand_contact.py` (resumes), `letters.py` (cover letters and tracker), `collect_facts.py`, `scan_projects.py`, `site_data.py` and `forgejo.py` (project tooling). | you |
| `private/` *ignored* | `contact.toml` (postal address), `resumes/library.toml` (the resume library), `resumes/<variant>/resume.md` with its PDF beside it, `share/<variant>/` (resumes with the address), `applications/<company>/<title>/` (one folder per posting or cover letter), `applications/conditions.toml` (your ranked job conditions), `notes/` (handoffs and audits from other tools). | you; the `make` targets write the PDFs and `applications/INDEX.md` |
| `facts/` *ignored* | Per-repo facts and `DIGEST.md`, from private repos; `review/<page>.md` notes comparing a page with its repo. | `make facts`; review notes by hand or an agent |
| `build/` *ignored* | `html2pdf`, compiled from `print/html2pdf.swift`. | `make` |
| `public/` *ignored* | The built site. | `hugo` |

## Development
Run the local server with live reload:
```bash
hugo serve
```

Build the production site:
```bash
hugo --minify
```

## Studio
```bash
make studio
```

A local editor at http://127.0.0.1:1314 (this machine only; Ctrl-C stops it):

- **Projects**: every page in `content/projects/`, its text and settings editable, beside
  its repo facts (`make facts`) and any review notes in `facts/review/<page>.md`. Save
  writes the page file; commit it as usual.
- **Resumes**: the resume library, `private/resumes/library.toml`. Every job, project and
  skill line lives there once; each variant ticks which of them it shows, in what order.
  Text edits are shared by every variant. Items marked *unverified* (like the June 2026
  resume's material) are offered but never switched on for you. "Save & build PDFs" writes
  every variant and reports its page count.
- **Self-tests**: questions to answer cold before keeping a claim, stored in the same
  library (`[[selftest]]`). Each resume item can name the tests that back it; an item is
  flagged *test pending* until all of them are marked passed, and the side panel lists, per
  variant, which shown items are still waiting.

## Resume Workflow
Every resume is composed from `private/resumes/library.toml` (see Studio) into one
Markdown file, and every one is built the same way:

```bash
make resumes
```

`scripts/build_resumes.sh` runs pandoc to standalone HTML with
`print/resume.css`, then `print/html2pdf.swift` (compiled once to
`build/html2pdf`) prints it to a US Letter PDF. Every PDF is named after you
(`Jack-Hannon-Resume.pdf`, from `file_name` in `data/contact.toml`), so each
variant gets its own folder:

| Variant | Source | PDF |
|---|---|---|
| automation (site "Resume") | `content/resume/_index.md` | `static/resume/automation/` |
| hpc | `content/resume-hpc/_index.md` | `static/resume/hpc/` |
| any private variant | `private/resumes/<variant>/resume.md` | the same folder |

Those Markdown files are generated: change resumes in the studio or the library, not
there. A variant's `target` decides where it goes: `content/<section>/_index.md` makes it
public (the page gets `layout: "resume"` and `resume_variant`), and
`private/resumes/<name>/resume.md` keeps it private. Without a library, `make resumes`
builds the Markdown files as they are.

The look (Charter, embedded in the PDF so it shows the same everywhere, with a navy
accent) is in `print/resume.css`; cover letters use it too, with `print/letter.css` on top.

Commit the regenerated public PDFs; the site links to them. Nothing under
`private/` is tracked or published.

### Contact details

Phone, email, GitHub and website live in `data/contact.toml`, the one place to
change them. Resumes and the contact page show them through a placeholder that
names the fields to show, e.g. `{{% contact "phone,email,github,website" %}}`;
Hugo fills it in on the site and `scripts/expand_contact.py` fills it in for PDFs.

A postal address never goes in that file. To send someone a resume with your
address, put it in the gitignored `private/contact.toml` (`address = "..."`) and run:

```bash
make share-resumes
```

Every variant is built with the address on its own line into `private/share/<variant>/`,
which is gitignored. The site and `make resumes` never include it.

## Cover Letters and Applications
Everything here lives in `private/applications/`, which is gitignored.

```bash
make save COMPANY="Acme" TITLE="Data Center Technician" LINK="https://..."  # keep a posting you are weighing (status "saved", no letter)
make letter COMPANY="Acme" TITLE="Data Center Technician"   # new folder: private/applications/acme/data-center-technician/
make letters                                                # build every letter.md into <Name>-Cover-Letter.pdf
make applications                                           # tracker table; also writes private/applications/INDEX.md
```

Paste only the body of the letter into `letter.md`, below the marker line. The
header (name, location, phone, email), date, company, role line, greeting and
sign-off are added when it is built, in the resume style with wider margins.
`job.toml` can override the location for one letter, and `street_address = true`
adds the postal address from `private/contact.toml` when a posting asks for it.
A saved posting records where it is, the pay, and which requirements you meet
(`have`) or don't (`missing`); `make letter` on it later adds the letter and moves it
to drafted. Track each application in its `job.toml`: status (saved, drafted, applied,
interviewing, offer, rejected, withdrawn), date applied, which resume you sent,
the posting link, a named recipient, and notes. Name, signature and file name come from
`data/contact.toml`.

Postings are scored against your job conditions, ranked in
`private/applications/conditions.toml` (written with a default order the first time the
tracker runs; reorder it and change the weights to suit). In each `job.toml`, list the
conditions a posting fails in `fails` and the ones it doesn't state in `unclear`. Its cost
is the failed weights plus half the unclear ones; the tracker sorts lowest cost first and
shows which conditions each posting misses.

## Finding Stale or Missing Project Pages
```bash
make scan
```

Lists repos under `~/projects` (plus the app projects locallm built, in `~/projects/locallm/data/apps`, and retired repos in `~/projects/defunct`) with recent activity, authorship, and whether a
project page exists or has fallen behind the repo. With a Forgejo token (see
below) it also lists Forgejo repos that are not cloned locally. A page whose file name differs
from its repo sets `forgejo_repo:` in front matter.

## Collecting Project Facts
```bash
make facts
```

Writes mechanical facts about every repo under `~/projects` (commit history,
authorship, lines by language, test files, dependencies, docs, README excerpt)
to `facts/<repo>.json` and `facts/DIGEST.md`. With a Forgejo token it also
covers repos that exist only on Forgejo. `facts/` is gitignored: it holds
details from private repos and is source material for pages and resumes, not
something to publish.

Forgejo token, read by `scripts/forgejo.py`: the `FORGEJO_TOKEN` environment
variable, or the macOS Keychain item `cvportal-forgejo`. Store it with
`security add-generic-password -U -a thefed -s cvportal-forgejo -w` (it prompts
for the token) and test it with `make forgejo-check`.

## Site Data
```bash
make site-data
```

Writes the two small data files the site shows, from local sources, and
nothing else: `data/project_activity.json` (each project page's last commit
date, from `facts/`, shown as "Last active" on cards and pages) and
`data/vplan_tunnel.json` (weekly WireGuard tunnel reliability from vplan's
watchdog tally, drawn by the `tunnel-chart` shortcode on the vplan page). Only
page slugs, dates and counts go in them. Run `make facts` first, then commit
the files.

## Project Screenshots and Recordings

Project pages automatically show supported screenshots and short recordings
dropped in `static/img/projects/<project-file-name>/`. The project file name is
the Markdown file name without `.md`: for example, `myvm.md` uses
`static/img/projects/myvm/`, and `polyspeak.md` uses
`static/img/projects/polyspeak/`.

```yaml
# Optional: add captions, custom alt text, or a video poster through front matter.
media:
  - src: "/img/projects/myvm/launcher.png"
    alt: "myvm launcher showing configured virtual machines"
    caption: "VM profiles and runtime state in the launcher."
  - type: "video"
    src: "/img/projects/bad/node-triage.mp4"
    mime: "video/mp4"
    poster: "/img/projects/bad/node-triage-poster.png"
    caption: "A short node-triage workflow."
```

Automatically discovered files may use the following extensions: `avif`, `gif`,
`jpeg`, `jpg`, `png`, `webp`, `mp4`, and `webm`. Use the optional front matter
above only when a caption, custom alt text, or video poster matters. Media is
not rendered at all when neither the directory nor front matter provides media,
so unfinished projects remain clean.

## Deployment
CI runs on pushes to `main` and deploys to GitHub Pages using the workflow in
`.github/workflows/hugo.yml`.

`main` is pushed to both the LAN Forgejo (`fedorigin`) and GitHub (`origin`); only
the GitHub push deploys. Project data on the site comes from `make facts` and
`make site-data`, run locally and committed.

## Contributing Notes
- Keep content files in lowercase, hyphenated names (e.g., `content/projects/myvm.md`).
- Avoid editing `public/` directly; it is generated by Hugo.
- Keep changes to `config.toml` minimal and review menu/baseURL edits carefully.
