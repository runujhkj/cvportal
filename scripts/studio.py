#!/usr/bin/env python3
"""Studio: edit project pages and compose resumes in the browser. Run with `make studio`.

Serves scripts/studio.html at http://127.0.0.1:1314 (this machine only) and a small JSON API:

  GET  /api/projects            every project page, with its repo facts and review notes
  PUT  /api/projects/<slug>     save a page's front matter and body
  GET  /api/resume              the resume library (private/resumes/library.toml)
  PUT  /api/resume              save it
  GET  /api/resume/preview/<v>  a variant's composed Markdown
  POST /api/resume/build        compose every variant, print the PDFs, report page counts
  GET  /pdf/<v>                 a variant's PDF

It changes files and nothing else: commit what you want to keep with git as usual.
"""

import json
import re
import subprocess
import sys
import tomllib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import frontmatter  # noqa: E402
import resume_compose  # noqa: E402

PAGES = ROOT / "content" / "projects"
FACTS = ROOT / "facts"
REVIEWS = FACTS / "review"
HTML2PDF = ROOT / "build" / "html2pdf"
PORT = 1314
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")


def facts_by_page():
    found = {}
    for path in FACTS.glob("*.json"):
        f = json.loads(path.read_text())
        slug = (f.get("page") or {}).get("slug")
        if not slug:
            continue
        last = (f.get("commits") or {}).get("last") or ""
        if slug not in found or last > found[slug][0]:
            found[slug] = (last, f)
    return {slug: f for slug, (_, f) in found.items()}


def facts_summary(f):
    if not f:
        return None
    commits = f.get("commits") or {}
    langs = f.get("lines_by_language") or f.get("bytes_by_language") or {}
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:5]
    return {
        "repo": f.get("forgejo_name") or f.get("name"), "source": f.get("source"), "kind": f.get("kind"),
        "commits": commits.get("total"), "last_90d": commits.get("last_90d"),
        "first": commits.get("first"), "last": commits.get("last"),
        "languages": [f"{k} {v:,}" for k, v in top], "test_files": f.get("test_files"),
        "recent": f.get("recent_commits") or [], "readme": f.get("readme_excerpt") or "",
    }


def projects():
    facts = facts_by_page()
    activity = json.loads((ROOT / "data" / "project_activity.json").read_text())
    out = []
    for path in sorted(PAGES.glob("*.md")):
        if path.name == "_index.md":
            continue
        slug = path.stem
        front, body = frontmatter.split(path.read_text(encoding="utf-8"))
        f = facts.get(slug)
        review = None
        for name in (slug, (f or {}).get("forgejo_name"), (f or {}).get("name")):
            if name and (REVIEWS / f"{name}.md").is_file():
                review = (REVIEWS / f"{name}.md").read_text(encoding="utf-8")
                break
        out.append({"slug": slug, "front": front, "body": body, "facts": facts_summary(f),
                    "review": review, "last_active": activity.get(slug)})
    return out


def save_project(slug, data):
    path = PAGES / f"{slug}.md"
    if not SLUG.match(slug) or not path.is_file():
        raise ValueError(f"no project page {slug}")
    front = data["front"]
    if not isinstance(front, dict) or not front.get("title"):
        raise ValueError("a page needs a title")
    text = frontmatter.join(front, data.get("body", ""))
    frontmatter.split(text)  # refuse to write anything this reader can't read back
    path.write_text(text, encoding="utf-8")


def check_library(library):
    resume_compose.normalize(library)
    ids = [e["id"] for e in library["entry"]]
    items = [i["id"] for e in library["entry"] for i in e["item"]]
    tests = [x["id"] for x in library["selftest"]]
    for kind, seen in (("entry", ids), ("item", items), ("self-test", tests)):
        dupes = {x for x in seen if seen.count(x) > 1}
        if dupes:
            raise ValueError(f"duplicate {kind} ids: {', '.join(sorted(dupes))}")
    for x in library["selftest"]:
        if x.get("status", "untested") not in ("untested", "passed", "failed"):
            raise ValueError(f"self-test {x['id']}: status must be untested, passed or failed")
    unknown = sorted({t for e in library["entry"] for i in e["item"] for t in i.get("tests", []) if t not in tests})
    if unknown:
        raise ValueError(f"items name unknown self-tests: {', '.join(unknown)}")
    for name, v in library["variant"].items():
        if not SLUG.match(name):
            raise ValueError(f"variant name {name!r}: use lowercase letters, digits and dashes")
        target = v.get("target", "")
        if not (re.fullmatch(r"content/[a-z0-9-]+/_index\.md", target) or target == f"private/resumes/{name}/resume.md"):
            raise ValueError(f"variant {name}: target must be content/<section>/_index.md or private/resumes/{name}/resume.md")
        missing = [x for s in v["section"] for x in s.get("entries", []) if x not in ids]
        missing += [x for x in v["items"] if x not in items]
        if missing:
            raise ValueError(f"variant {name} names unknown ids: {', '.join(missing)}")
    return library


def pdf_path(library, name):
    v = library["variant"][name]
    file_name = tomllib.loads((ROOT / "data" / "contact.toml").read_text())["file_name"]
    folder = ROOT / "static" / "resume" / name if resume_compose.public(v) else ROOT / v["target"].rsplit("/", 1)[0]
    return folder / f"{file_name}-Resume.pdf"


def page_count(path):
    return len(re.findall(rb"/Type\s*/Page[^s]", path.read_bytes())) if path.is_file() else None


def build(library):
    resume_compose.compose(library)
    if not HTML2PDF.exists():
        subprocess.run(["make", "build/html2pdf"], cwd=ROOT, check=True, capture_output=True)
    r = subprocess.run(["scripts/build_resumes.sh", str(HTML2PDF)], cwd=ROOT, capture_output=True, text=True)
    pages = {name: {"pages": page_count(pdf_path(library, name)), "expected": v.get("pages", 1)}
             for name, v in library["variant"].items()}
    return {"ok": r.returncode == 0, "log": (r.stdout + r.stderr)[-4000:], "pages": pages}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def send(self, status, body, kind="application/json"):
        data = body if isinstance(body, bytes) else (json.dumps(body) if kind == "application/json" else body).encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def read_json(self):
        return json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")

    def handle_any(self, method):
        path = self.path.split("?", 1)[0]
        try:
            if method == "GET" and path == "/":
                return self.send(200, (ROOT / "scripts" / "studio.html").read_bytes(), "text/html; charset=utf-8")
            if method == "GET" and path == "/api/projects":
                return self.send(200, projects())
            if method == "PUT" and path.startswith("/api/projects/"):
                save_project(path.rsplit("/", 1)[1], self.read_json())
                return self.send(200, {"saved": True})
            if path.startswith("/api/resume") or path.startswith("/pdf/"):
                library = resume_compose.load()
                if library is None and not (method == "PUT" and path == "/api/resume"):
                    return self.send(404, {"error": f"no {resume_compose.LIBRARY.relative_to(ROOT)} yet"})
                if method == "GET" and path == "/api/resume":
                    pages = {n: page_count(pdf_path(library, n)) for n in library["variant"]}
                    return self.send(200, {"library": library, "pages": pages})
                if method == "PUT" and path == "/api/resume":
                    library = check_library(self.read_json())
                    resume_compose.save(library)
                    return self.send(200, {"saved": True})
                name = path.rsplit("/", 1)[1]
                if method == "GET" and path.startswith("/api/resume/preview/") and name in library["variant"]:
                    return self.send(200, resume_compose.render(library, name), "text/plain; charset=utf-8")
                if method == "POST" and path == "/api/resume/build":
                    return self.send(200, build(library))
                if method == "GET" and path.startswith("/pdf/") and name in library["variant"]:
                    pdf = pdf_path(library, name)
                    if pdf.is_file():
                        return self.send(200, pdf.read_bytes(), "application/pdf")
            self.send(404, {"error": "not found"})
        except (ValueError, KeyError, AssertionError) as exc:
            self.send(400, {"error": str(exc)})

    def do_GET(self):
        self.handle_any("GET")

    def do_PUT(self):
        self.handle_any("PUT")

    def do_POST(self):
        self.handle_any("POST")


def main():
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"studio: http://127.0.0.1:{PORT}  (Ctrl-C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
