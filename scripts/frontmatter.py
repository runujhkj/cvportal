"""Read and write the YAML front matter this site's pages use, without a YAML library.

The pages use a small, regular subset: `key: value` where the value is a double-quoted
string, a JSON-style inline list, true/false or a number, and `key:` followed by
`  - "item"` lines for longer lists. Values are written back in that same style (strings
and items JSON-quoted, which is valid YAML), keys in their original order.
"""

import json
import re

KEY = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*)$")
ITEM = re.compile(r"^\s+-\s+(.*)$")
BLOCK_LISTS = {"current", "next"}  # written as "- item" lines; other lists inline


def _scalar(text):
    text = text.strip()
    if text in ("true", "false"):
        return text == "true"
    try:
        return json.loads(text)
    except ValueError:
        return text.strip("'")


def split(source):
    """(front matter dict, body text). A file without front matter gives ({}, source)."""
    if not source.startswith("---\n"):
        return {}, source
    end = source.index("\n---", 3)
    head, body = source[4:end], source[end + 4:]
    body = body[1:] if body.startswith("\n") else body
    front, key = {}, None
    for line in head.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        item = ITEM.match(line)
        if item and key is not None:
            front[key].append(_scalar(item.group(1)))
            continue
        m = KEY.match(line)
        if not m:
            raise ValueError(f"front matter line not understood: {line!r}")
        key, value = m.group(1), m.group(2)
        front[key] = [] if value == "" else _scalar(value)
    return front, body


def _dump(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(value, ensure_ascii=False)


def join(front, body, comment=""):
    lines = ["---"]
    if comment:
        lines += [f"# {line}" for line in comment.splitlines()]
    for key, value in front.items():
        if value is None or value == "" and key not in ("title",):
            continue
        if isinstance(value, list):
            if not value:
                continue
            if key in BLOCK_LISTS:
                lines.append(f"{key}:")
                lines += [f"  - {_dump(v)}" for v in value]
            else:
                lines.append(f"{key}: [{', '.join(_dump(v) for v in value)}]")
        else:
            lines.append(f"{key}: {_dump(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n" + (("\n" + body.lstrip("\n")) if body.strip() else "")
