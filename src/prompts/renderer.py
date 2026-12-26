from jinja2 import Environment, StrictUndefined
import logging
import re
import json

logger = logging.getLogger(__name__)


class PromptRenderer:

    def __init__(self):
        self.env = Environment(
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
            undefined=StrictUndefined,
        )

    def render(
        self,
        prompt: str,
        variables: dict,
        prompt_name=None,
    ) -> str:
        try:
            template = self.env.from_string(prompt)
            rendered = template.render(**variables)
            logger.debug("Prompt rendered as string: %s", prompt_name or "unknown")
            return rendered
        except Exception as e:
            logger.error("Failed to render prompt: %s", prompt_name or "unknown")
            raise e

    def render_messages(
        self,
        prompt: str,
        variables: dict,
        prompt_name=None,
    ) -> list:
        try:
            template = self.env.from_string(prompt)
            rendered = template.render(**variables)
            messages = self._parse_messages(rendered)
            logger.debug("Prompt rendered as messages: %s", prompt_name or "unknown")
            return messages
        except Exception as e:
            logger.error("Failed to render prompt as messages: %s", prompt_name or "unknown")
            raise e

    def _parse_messages(self, prompt: str) -> list:
        messages = []
        sections = {"system": None, "user": None}
        current = None

        for line in prompt.splitlines():
            lower = line.strip().lower()
            if lower == "# system":
                current = "system"
                sections[current] = []
                continue
            elif lower == "# user":
                current = "user"
                sections[current] = []
                continue

            if current:
                sections[current].append(line)

        if sections["system"]:
            messages.append({
                "role": "system",
                "content": "\n".join(sections["system"]).strip()
            })

        if sections["user"]:
            messages.append({
                "role": "user",
                "content": "\n".join(sections["user"]).strip()
            })

        if not messages:
            messages.append({
                "role": "user",
                "content": prompt.strip()
            })

        return messages
