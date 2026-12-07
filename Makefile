.PHONY: resumes share-resumes save letter letters applications serve scan facts site-data forgejo-check

HTML2PDF := build/html2pdf

$(HTML2PDF): print/html2pdf.swift
	mkdir -p build && swiftc -O $< -o $@

# Every resume, public and private, through one renderer (print/). See scripts/build_resumes.sh.
resumes: $(HTML2PDF)
	scripts/build_resumes.sh $(HTML2PDF)

# The same resumes with the postal address from private/contact.toml, into private/share/.
# Nothing it writes is tracked or published.
share-resumes: $(HTML2PDF)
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
