"""Static site files derived from config: per-target pages and docs/targets.json."""
from __future__ import annotations

from .config import DOCS_DIR, TARGETS_JSON
from .targets import Target

TEMPLATE_DIR = DOCS_DIR / "_shared"
PLACEHOLDER = "__TARGET_ID__"


def sync(targets: list[Target]) -> None:
    """Render docs/_shared/*.html into every docs/{id}/ and publish targets.json."""
    (DOCS_DIR / "targets.json").write_text(TARGETS_JSON.read_text(encoding="utf-8"), encoding="utf-8")
    for target in targets:
        target.docs_dir.mkdir(parents=True, exist_ok=True)
        for template in TEMPLATE_DIR.glob("*.html"):
            page = template.read_text(encoding="utf-8").replace(PLACEHOLDER, target.id)
            (target.docs_dir / template.name).write_text(page, encoding="utf-8", newline="\n")
