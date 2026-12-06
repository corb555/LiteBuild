"""Resolve explicitly owned LiteBuild configuration references.

``PROJECT``, ``DIR``, and ``VARS`` are YAML namespaces. ``BUILD`` is a
read-only LiteBuild namespace; step-local ``REQUIRES`` and ``INPUTS`` namespaces are supplied by the
command generator.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any


_REFERENCE = re.compile(r"(?<!\$)\{([A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)?)\}")
_RESERVED = frozenset({"PROJECT", "DIR", "VARS", "BUILD", "REQUIRES", "INPUTS"})


class NamespaceResolver:
    """Define reusable directory paths and configuration values.

    Use DIR and VARS references in workflow templates to share settings
    across steps and profiles.

    Technical:
        Resolve namespaced values with undefined-name and cycle diagnostics.

    Configuration:
        DIR: Named directory path templates, referenced as ``{DIR.NAME}``.
            Keys use uppercase letters, digits and underscores, beginning with
            a letter. Profile DIR.INPUT may override the global input path.
        VARS: Named configuration values, referenced as ``{VARS.NAME}``.
            Profile values override matching global names. Structured values
            may be stored for applications, but template references must
            resolve to scalars. Undefined references and cycles are errors.

    Args:
        context: Namespaces populated from validated configuration and LiteBuild.
    """

    def __init__(self, context: Mapping[str, Any], *, allowed_locals: frozenset[str] = frozenset()):
        self.context = context
        self.allowed_locals = allowed_locals

    def resolve(self, value: Any, *, location: str = "template") -> Any:
        """Resolve references recursively, preserving non-string data types.

        Args:
            value: String, list, dictionary, or non-template scalar.
            location: Configuration location to include in errors.

        Returns:
            Resolved value with the same outer type as the input.

        Raises:
            ValueError: For unknown references, cycles, or unsupported syntax.
        """
        return self._resolve(value, location, ())

    def _resolve(self, value: Any, location: str, active: tuple[str, ...]) -> Any:
        if isinstance(value, dict):
            return {key: self._resolve(item, f"{location}.{key}", active)
                    for key, item in value.items()}
        if isinstance(value, list):
            return [self._resolve(item, f"{location}[{index}]", active)
                    for index, item in enumerate(value)]
        if not isinstance(value, str):
            return value

        def replace(match: re.Match) -> str:
            reference = match.group(1)
            if "." not in reference:
                if reference in self.allowed_locals:
                    return match.group(0)
                raise ValueError(
                    f"{location}: unqualified or unknown reference {{{reference}}}. "
                    "Use a declared qualified namespace reference or a supported step-local field."
                )
            section, key = reference.split(".", 1)
            if section not in _RESERVED:
                raise ValueError(f"{location}: unknown namespace {{{reference}}}.")
            namespace = self.context.get(section)
            if not isinstance(namespace, Mapping) or key not in namespace:
                raise ValueError(f"{location}: undefined reference {{{reference}}}.")
            if reference in active:
                chain = " -> ".join((*active, reference))
                raise ValueError(f"{location}: circular configuration reference: {chain}")
            resolved = self._resolve(namespace[key], reference, (*active, reference))
            if isinstance(resolved, (dict, list)):
                raise ValueError(f"{location}: {{{reference}}} must resolve to a scalar value.")
            return str(resolved)

        result = _REFERENCE.sub(replace, value)
        # Reject malformed qualified references (including unexpected punctuation).
        # Shell ${VAR} expansion and workflow-only placeholders are handled by caller.
        for expression in re.findall(r"(?<!\$)\{([^{}]+)\}", result):
            root = expression.partition(".")[0]
            if re.match(r"^(?:INPUTS|REQUIRES)\[", root) or root in _RESERVED:
                raise ValueError(f"{location}: invalid namespace reference {{{expression}}}.")
        return result


def resolve_template(value: str, context: Mapping[str, Any], *, location: str = "template") -> str:
    """Resolve one namespaced template for reporting and provenance callers."""
    resolved = NamespaceResolver(context).resolve(value, location=location)
    if not isinstance(resolved, str):
        raise ValueError(f"{location}: expected a string template.")
    return resolved
