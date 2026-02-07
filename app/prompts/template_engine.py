"""Jinja2-based prompt template renderer."""

from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.config import settings
from app.utils.logging import get_logger

logger = get_logger("prompts.template_engine")

_SYSTEM_BLOCK = "system"
_USER_BLOCK = "user"


class TemplateEngine:
    """Renders prompt templates from filesystem with optional DB overrides."""

    def __init__(self, prompts_dir: str | Path | None = None):
        self._prompts_dir = Path(prompts_dir or settings.prompts_dir)
        self._env = Environment(
            loader=FileSystemLoader(str(self._prompts_dir)),
            autoescape=select_autoescape([]),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        self._overrides: dict[str, str] = {}  # template_name → raw template text

    def set_override(self, template_name: str, template_text: str) -> None:
        """Set a runtime override for a template (from DB)."""
        self._overrides[template_name] = template_text
        logger.info("Template override set for: %s", template_name)

    def clear_override(self, template_name: str) -> None:
        self._overrides.pop(template_name, None)

    def render(self, template_name: str, variables: dict) -> tuple[str, str]:
        """Render a template and extract system/user blocks.

        Returns (system_prompt, user_prompt).
        """
        if template_name in self._overrides:
            template = self._env.from_string(self._overrides[template_name])
        else:
            template = self._env.get_template(template_name)

        # Render with block extraction
        rendered = template.render(**variables)

        # Try block-based extraction ({% block system %}...{% endblock %})
        system_prompt, user_prompt = self._extract_blocks(template_name, template, variables)
        if system_prompt or user_prompt:
            return system_prompt, user_prompt

        # Fallback: use marker-based splitting
        return self._split_by_markers(rendered)

    def _extract_blocks(self, template_name: str, template, variables: dict) -> tuple[str, str]:
        """Extract named blocks from a Jinja2 template."""
        system_prompt = ""
        user_prompt = ""

        try:
            if _SYSTEM_BLOCK in template.blocks:
                system_parts = list(template.blocks[_SYSTEM_BLOCK](template.new_context(variables)))
                system_prompt = "".join(system_parts).strip()
            if _USER_BLOCK in template.blocks:
                user_parts = list(template.blocks[_USER_BLOCK](template.new_context(variables)))
                user_prompt = "".join(user_parts).strip()
        except Exception:
            logger.debug("Block extraction failed for %s, using fallback", template_name)

        return system_prompt, user_prompt

    def _split_by_markers(self, rendered: str) -> tuple[str, str]:
        """Fallback: split rendered text by --- SYSTEM --- / --- USER --- markers."""
        system_marker = "--- SYSTEM ---"
        user_marker = "--- USER ---"

        if system_marker in rendered and user_marker in rendered:
            parts = rendered.split(user_marker, 1)
            system_part = parts[0].replace(system_marker, "").strip()
            user_part = parts[1].strip()
            return system_part, user_part

        # No markers: treat entire content as user prompt
        return "", rendered.strip()

    def list_templates(self) -> list[str]:
        """List available template filenames."""
        templates = list(self._env.list_templates())
        # Add overrides that might not be on disk
        for name in self._overrides:
            if name not in templates:
                templates.append(name)
        return sorted(templates)
