#!/usr/bin/env bash
# Builds every resume to PDF with one renderer: contact placeholders filled from
# data/contact.toml, pandoc to standalone HTML styled by print/resume.css, then the
# system WebKit (print/html2pdf.swift, compiled to build/html2pdf) to US Letter PDF.
#
# Each PDF is named after the person (<file_name>-Resume.pdf, from data/contact.toml),
# so every variant gets its own folder:
#   public:  content/<section>/_index.md with `resume_variant: "<variant>"` in its front
#            matter -> static/resume/<variant>/, where the site's Download button points
#   private: private/resumes/<variant>/resume.md -> the same folder (gitignored)
# No postal address is ever included.
#
# --share: every variant, public and private, is built with the postal address from
# private/contact.toml into private/share/<variant>/ (gitignored), for sending to one person.
set -euo pipefail
cd "$(dirname "$0")/.."
html2pdf=${1:-build/html2pdf}
mode=${2:-}
css=print/resume.css
pdf=$(python3 -c 'import tomllib; print(tomllib.load(open("data/contact.toml", "rb"))["file_name"])')-Resume.pdf
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

address_flag=""
if [ "$mode" = "--share" ]; then
  address_flag="--with-address"
fi

build() {  # variant source output-root
  local md="$tmp/$1.md" html="$tmp/$1.html" out="$3/$1"
  [ -n "$address_flag" ] && out=private/share/$1
  mkdir -p "$out"
  python3 scripts/expand_contact.py "$2" $address_flag > "$md"
  pandoc "$md" -o "$html" --from markdown --standalone --embed-resources --css="$css" \
    -M title="" -M pagetitle="Jeffrey Hannon Jr. — Resume"
  "$html2pdf" "$html" "$out/$pdf" 0.45 0.6
  echo "built $out/$pdf"
}

for md in content/*/_index.md; do
  variant=$(sed -n 's/^resume_variant: *"\{0,1\}\([a-z0-9-]*\)"\{0,1\} *$/\1/p' "$md")
  [ -n "$variant" ] && build "$variant" "$md" static/resume
done

for md in private/resumes/*/resume.md; do
  [ -e "$md" ] || continue
  build "$(basename "$(dirname "$md")")" "$md" private/resumes
done
