from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from jinja2 import Environment, FileSystemLoader, TemplateNotFound

_VERSION_RE = re.compile(r"\.v(\d+)\.jinja2$")


class PromptManager:
    """
    Loads and renders Jinja2 prompt templates stored under a prompts/ directory.

    Template layout:
        prompts/<agent>/<name>.v<N>.jinja2   — versioned templates
        prompts/_partials/<file>.jinja2       — shared includes

    Templates reference partials with:  {% include '_partials/foo.jinja2' %}
    """

    def __init__(self, prompts_dir: Path | str | None = None) -> None:
        if prompts_dir is None:
            # <project_root>/prompts/ resolved from this file's location
            prompts_dir = Path(__file__).parent.parent.parent / "prompts"
        self._base = Path(prompts_dir).resolve()
        self._env = Environment(
            loader=FileSystemLoader(str(self._base)),
            trim_blocks=True,       # strip newline after block tags
            lstrip_blocks=True,     # strip leading whitespace before block tags
            keep_trailing_newline=True,
            autoescape=False,       # prompts are plain text, never HTML
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def list_versions(self, agent: str, name: str) -> list[int]:
        """Return sorted list of available version numbers for a template."""
        agent_dir = self._base / agent
        if not agent_dir.is_dir():
            return []
        return sorted(
            int(m.group(1))
            for path in agent_dir.glob(f"{name}.v*.jinja2")
            if (m := _VERSION_RE.search(path.name))
        )

    def render(
        self,
        agent: str,
        name: str,
        version: int | None = None,
        **context: Any,
    ) -> str:
        """
        Render a versioned template with the given context kwargs.

        If *version* is None the highest available version is used.
        Raises FileNotFoundError with a descriptive message when the template
        cannot be located.
        """
        if version is None:
            versions = self.list_versions(agent, name)
            if not versions:
                raise FileNotFoundError(
                    f"No templates found for agent={agent!r} name={name!r} "
                    f"under {self._base / agent}"
                )
            version = versions[-1]

        template_path = f"{agent}/{name}.v{version}.jinja2"
        try:
            template = self._env.get_template(template_path)
        except TemplateNotFound:
            raise FileNotFoundError(
                f"Template not found: {template_path!r} (prompts dir: {self._base})"
            ) from None

        return template.render(**context)
