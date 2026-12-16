from html import escape
from typing import Any, Iterable


BRAND_ACCENT = "#434b56"
BRAND_TEXT = "#eef2f5"
BRAND_EDGE = "#606b7a"
BRAND_PANEL = "#222426"
BRAND_BODY_TEXT = "#d8dcde"


def brand_dependency_diagram(diagram: str) -> str:
    """Style dependency node roles without changing graph structure."""
    return (diagram + "\n"
            f"    classDef root fill:{BRAND_ACCENT},stroke:{BRAND_EDGE},color:{BRAND_TEXT}\n"
            f"    classDef process fill:{BRAND_PANEL},stroke:{BRAND_EDGE},color:{BRAND_BODY_TEXT}")


class _Contents:
    """Track heading locations and deferred TOC placement for either writer."""

    def __init__(self) -> None:
        self.headings: list[tuple[int, str, str]] = []
        self.placements: dict[int, int] = {}

    def register(self, level: int, text: str) -> str:
        anchor = f"lw-section-{len(self.headings) + 1}"
        self.headings.append((level, text, anchor))
        return anchor

    def request(self, position: int, max_depth: int) -> None:
        if not isinstance(max_depth, int) or isinstance(max_depth, bool) or not 2 <= max_depth <= 6:
            raise ValueError("TOC max_depth must be an integer from 2 to 6")
        self.placements[position] = max_depth

    def entries(self, max_depth: int) -> list[tuple[int, str, str]]:
        return [(level, text, anchor) for level, text, anchor in self.headings
                if 2 <= level <= max_depth]


class MarkdownWriter:
    """Builds a Markdown document using a simple block/inline writer API."""

    def __init__(self) -> None:
        self._blocks: list[str] = []
        self._in_line_group = False
        self._contents = _Contents()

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
        text = text.strip()
        anchor = self._contents.register(level, text)
        label = escape(text)
        if level <= 2:
            label = (f'<span style="background-color:{BRAND_ACCENT};'
                     f'color:{BRAND_TEXT};padding:2px 6px">{label}</span>')
        self._blocks.append(f'<a id="{anchor}"></a>\n\n{"#" * level} {label}')

    def table_of_contents(self, max_depth: int = 3) -> None:
        """Insert a deferred contents list at the current document position.

        Args:
            max_depth: Deepest heading level to include (2 through 6).
                Level-one document titles are excluded.
        """
        self._contents.request(len(self._blocks), max_depth)
        self._in_line_group = False
        self._blocks.append("")

    def _render_contents(self, max_depth: int) -> str:
        entries = self._contents.entries(max_depth)
        if not entries:
            return ""
        lines = ["## Contents", ""]
        for level, text, anchor in entries:
            label = escape(text).replace("[", "&#91;").replace("]", "&#93;")
            lines.append(f'{"    " * (level - 2)}- [{label}](#{anchor})')
        return "\n".join(lines)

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

    def mermaid_diagram(self, diagram: str, *, dependency_graph: bool = False) -> None:
        if dependency_graph:
            diagram = brand_dependency_diagram(diagram)
        self.code_block(diagram, language="mermaid")

    def horizontal_rule(self) -> None:
        self._in_line_group = False
        self._blocks.append("---")

    def render(self) -> str:
        if not self._blocks:
            return ""
        blocks = [self._render_contents(self._contents.placements[index])
                  if index in self._contents.placements else block
                  for index, block in enumerate(self._blocks)]
        return "\n\n".join(blocks) + "\n"
