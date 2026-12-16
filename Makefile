.PHONY: help compose resumes share-resumes studio save letter letters applications serve scan facts site-data forgejo-check

HTML2PDF := build/html2pdf

# `make` alone prints the task list. Details: README.md, "What It Does".
help:
	@echo "cvportal tasks (details in README.md):"
	@echo "  make studio          edit project pages, resumes and self-tests at http://127.0.0.1:1314"
	@echo "  make serve           preview the site at http://localhost:1313/cvportal/"
	@echo "  make compose         write each resume's Markdown from private/resumes/library.toml"
	@echo "  make resumes         compose, then build every resume PDF"
	@echo "  make share-resumes   the same PDFs with your postal address, into private/share/"
	@echo "  make save COMPANY=.. TITLE=.. LINK=..   save a posting you're weighing"
	@echo "  make letter COMPANY=.. TITLE=..         start a cover letter"
	@echo "  make letters         build every cover letter PDF"
	@echo "  make applications    application tracker (also writes private/applications/INDEX.md)"
	@echo "  make scan            repos with missing or stale project pages"
	@echo "  make facts           collect repo facts into facts/"
	@echo "  make site-data       refresh data/*.json for the site (run make facts first)"
	@echo "  make forgejo-check   test the Forgejo token"

$(HTML2PDF): print/html2pdf.swift
	mkdir -p build && swiftc -O $< -o $@

# Write each resume's Markdown from private/resumes/library.toml (skipped if there is none).
compose:
	python3 scripts/resume_compose.py

# Every resume, public and private, through one renderer (print/). See scripts/build_resumes.sh.
resumes: $(HTML2PDF) compose
	scripts/build_resumes.sh $(HTML2PDF)

# The same resumes with the postal address from private/contact.toml, into private/share/.
# Nothing it writes is tracked or published.
share-resumes: $(HTML2PDF) compose
	scripts/build_resumes.sh $(HTML2PDF) --share

# Cover letters and the application tracker, all under the gitignored private/applications/.
save:
	@python3 scripts/letters.py save "$(COMPANY)" "$(TITLE)" "$(LINK)"

letter:
	@python3 scripts/letters.py new "$(COMPANY)" "$(TITLE)"

letters: $(HTML2PDF)
	@python3 scripts/letters.py build

applications:
	@python3 scripts/letters.py list

serve:
	hugo server --port 1313

# Edit project pages and compose resumes in the browser: http://127.0.0.1:1314
studio: $(HTML2PDF)
	python3 scripts/studio.py

scan:
	python3 scripts/scan_projects.py

facts:
	python3 scripts/collect_facts.py

# The small public data files the site shows (project last-active dates, vplan tunnel chart).
# Run `make facts` first; commit the files it writes under data/.
site-data:
	python3 scripts/site_data.py

forgejo-check:
	python3 scripts/forgejo.py
