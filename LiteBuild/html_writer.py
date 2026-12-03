import html
from dataclasses import dataclass
from typing import Any, Iterable


@dataclass(frozen=True)
class _HtmlFragment:
    """Marks already-formatted HTML so it is not double-escaped."""

    content: str


class HtmlWriter:
    """Builds a self-contained HTML5 document using the same writer API."""

    _DEFAULT_CSS = """
        body {
            font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
            line-height: 1.6;
            color: #1f2937;
            max-width: 920px;
            margin: 2rem auto;
            padding: 0 1.25rem;
        }
        h1, h2, h3, h4 {
            color: #111827;
            margin-top: 1.5rem;
            margin-bottom: 0.5rem;
        }
        hr {
            border: 0;
            border-top: 1px solid #e5e7eb;
            margin: 1.5rem 0;
        }
        code {
            font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
            font-size: 0.9em;
            background: #f3f4f6;
            padding: 0.15em 0.35em;
            border-radius: 4px;
        }
        pre {
            background: #f8fafc;
            border: 1px solid #e5e7eb;
            border-radius: 6px;
            padding: 0.85rem 1rem;
            overflow-x: auto;
        }
        pre code {
            background: none;
            padding: 0;
        }
        pre.mermaid {
            background: #ffffff;
            text-align: center;
        }
        blockquote {
            margin: 0.75rem 0;
            padding: 0.5rem 1rem;
            border-left: 4px solid #d1d5db;
            color: #4b5563;
            background: #f9fafb;
        }
        .line-group {
            margin: 0.75rem 0;
        }
        ul {
            margin: 0.5rem 0 1rem 0;
            padding-left: 1.5rem;
        }
    """.strip()

    def __init__(self, title: str = "Workflow Report") -> None:
        self._title = title
        self._blocks: list[str] = []
        self._line_group: list[str] = []
        self._has_mermaid = False

    # --- Inline helpers ---

    def bold(self, *parts: Any) -> _HtmlFragment:
        return _HtmlFragment(f"<strong>{self._render_parts(parts)}</strong>")

    def italic(self, *parts: Any) -> _HtmlFragment:
        return _HtmlFragment(f"<em>{self._render_parts(parts)}</em>")

    def code(self, text: str) -> _HtmlFragment:
        return _HtmlFragment(f"<code>{html.escape(text)}</code>")

    def _render_part(self, part: Any) -> str:
        if isinstance(part, _HtmlFragment):
            return part.content
        return html.escape(str(part))

    def _render_parts(self, parts: Iterable[Any]) -> str:
        return "".join(self._render_part(part) for part in parts)

    def _flush_lines(self) -> None:
        if self._line_group:
            joined = "<br>\n".join(self._line_group)
            self._blocks.append(f'<div class="line-group">\n{joined}\n</div>')
            self._line_group.clear()

    # --- Block elements ---

    def header(self, level: int, text: str) -> None:
        self._flush_lines()
        level = max(1, min(6, level))
        self._blocks.append(f"<h{level}>{html.escape(text.strip())}</h{level}>")

    def line(self, *parts: Any) -> None:
        self._line_group.append(self._render_parts(parts))

    def paragraph(self, *parts: Any) -> None:
        self._flush_lines()
        self._blocks.append(f"<p>{self._render_parts(parts)}</p>")

    def blockquote(self, text: str) -> None:
        self._flush_lines()
        escaped = "<br>\n".join(html.escape(line) for line in text.strip().splitlines())
        self._blocks.append(f"<blockquote>{escaped}</blockquote>")

    def bullet_list(self, items: Iterable[Any]) -> None:
        self._flush_lines()
        rendered_items = []
        for item in items:
            if isinstance(item, (list, tuple)):
                content = self._render_parts(item)
            else:
                content = self._render_part(item)
            rendered_items.append(f"  <li>{content}</li>")
        if rendered_items:
            self._blocks.append("<ul>\n" + "\n".join(rendered_items) + "\n</ul>")

    def code_block(self, code: str, language: str = "") -> None:
        self._flush_lines()
        class_attr = f' class="language-{html.escape(language)}"' if language else ""
        escaped = html.escape(code.rstrip())
        self._blocks.append(f"<pre><code{class_attr}>{escaped}</code></pre>")

    def mermaid_diagram(self, diagram: str) -> None:
        self._flush_lines()
        self._has_mermaid = True
        escaped = html.escape(diagram.rstrip(), quote=False)
        self._blocks.append(f'<pre class="mermaid">\n{escaped}\n</pre>')

    def horizontal_rule(self) -> None:
        self._flush_lines()
        self._blocks.append("<hr>")

    def render(self) -> str:
        self._flush_lines()
        body = "\n".join(self._blocks)
        mermaid_script = ""
        if self._has_mermaid:
            mermaid_script = (
                '\n<script type="module">\n'
                'import mermaid from "https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs";\n'
                'mermaid.initialize({ startOnLoad: true });\n'
                "</script>"
            )

        return (
            "<!DOCTYPE html>\n"
            '<html lang="en">\n'
            "<head>\n"
            '  <meta charset="UTF-8">\n'
            f"  <title>{html.escape(self._title)}</title>\n"
            f"  <style>\n{self._DEFAULT_CSS}\n  </style>\n"
            "</head>\n"
            "<body>\n"
            f"{body}{mermaid_script}\n"
            "</body>\n"
            "</html>\n"
        )