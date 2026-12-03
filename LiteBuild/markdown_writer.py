from typing import Any, Iterable


class MarkdownWriter:
    """Builds a Markdown document using a simple block/inline writer API."""

    def __init__(self) -> None:
        self._blocks: list[str] = []
        self._in_line_group = False

    # --- Inline helpers ---

    def bold(self, *parts: Any) -> str:
        return f"**{self._render_parts(parts)}**"

    def italic(self, *parts: Any) -> str:
        return f"_{self._render_parts(parts)}_"

    def code(self, text: str) -> str:
        if "`" in text:
            return f"`` {text} ``"
        return f"`{text}`"

    def _render_parts(self, parts: Iterable[Any]) -> str:
        return "".join(str(part) for part in parts)

    # --- Block elements ---

    def header(self, level: int, text: str) -> None:
        level = max(1, min(6, level))
        self._in_line_group = False
        self._blocks.append(f"{'#' * level} {text.strip()}")

    def line(self, *parts: Any) -> None:
        rendered = self._render_parts(parts)
        if self._in_line_group and self._blocks:
            self._blocks[-1] = f"{self._blocks[-1]}  \n{rendered}"
        else:
            self._blocks.append(rendered)
            self._in_line_group = True

    def paragraph(self, *parts: Any) -> None:
        self._in_line_group = False
        self._blocks.append(self._render_parts(parts))

    def blockquote(self, text: str) -> None:
        self._in_line_group = False
        quoted = "\n".join(
            f"> {line}" if line else ">"
            for line in text.strip().splitlines()
        )
        self._blocks.append(quoted)

    def bullet_list(self, items: Iterable[Any]) -> None:
        self._in_line_group = False
        lines = []
        for item in items:
            if isinstance(item, (list, tuple)):
                rendered = self._render_parts(item)
            else:
                rendered = str(item)
            lines.append(f"* {rendered}")
        if lines:
            self._blocks.append("\n".join(lines))

    def code_block(self, code: str, language: str = "") -> None:
        self._in_line_group = False
        fence = "```"
        while fence in code:
            fence += "`"
        self._blocks.append(f"{fence}{language}\n{code.rstrip()}\n{fence}")

    def mermaid_diagram(self, diagram: str) -> None:
        self.code_block(diagram, language="mermaid")

    def horizontal_rule(self) -> None:
        self._in_line_group = False
        self._blocks.append("---")

    def render(self) -> str:
        if not self._blocks:
            return ""
        return "\n\n".join(self._blocks) + "\n"