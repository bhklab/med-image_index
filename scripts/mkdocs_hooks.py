"""MkDocs hooks: pull files from outside docs/ into the site.

A page whose front matter has ``include: <path>`` (relative to the repository
root) is replaced by that file, minus its own YAML front matter. The skills and
the README stay the single source; the site never holds a copy.

Relative links are rewritten for every page, included or not, so a link that
works on GitHub also works on the site:

- a link into ``docs/`` points at that page,
- a link to ``skills/<name>/SKILL.md`` points at ``skills/<name>.md``,
- any other repository path points at the file on GitHub.
"""

from __future__ import annotations

import posixpath
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
GITHUB = "https://github.com/bhklab/med-image_index/blob/main/"

_FRONT_MATTER = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
_LINK = re.compile(r"(\]\()([^)\s]+)(\))")
_SKILL = re.compile(r"^skills/([^/]+)/SKILL\.md$")


def on_page_markdown(markdown, page, config, files):
    source = page.file.src_uri  # path inside docs/, e.g. "skills/table-one.md"
    include = page.meta.get("include")
    if include:
        path = REPO / include
        markdown = _FRONT_MATTER.sub("", path.read_text(encoding="utf-8"), count=1)
        origin = include
    else:
        origin = "docs/" + source

    def rewrite(match: re.Match[str]) -> str:
        target = match.group(2)
        if re.match(r"^[a-z]+:|^#|^/", target):
            return match.group(0)

        path, _, anchor = target.partition("#")
        resolved = posixpath.normpath(posixpath.join(posixpath.dirname(origin), path))
        skill = _SKILL.match(resolved)
        if skill:
            resolved = f"docs/skills/{skill.group(1)}.md"

        if resolved.startswith("docs/"):
            here = posixpath.dirname(source) or "."
            new = posixpath.relpath(resolved[len("docs/") :], here)
        else:
            new = GITHUB + resolved

        if anchor:
            new += "#" + anchor
        return match.group(1) + new + match.group(3)

    return _LINK.sub(rewrite, markdown)
