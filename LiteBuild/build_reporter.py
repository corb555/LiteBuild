from collections import defaultdict
from collections.abc import Mapping
from datetime import datetime
import argparse
from importlib.resources import files
import json
import logging
import re
import shlex
from pathlib import Path
from typing import Dict, Union

import networkx as nx

from LiteBuild.build_planner import BuildPlanner
from LiteBuild.html_writer import HtmlWriter
from LiteBuild.markdown_writer import MarkdownWriter
from LiteBuild.provenance import analyze_provenance, group_sources_by_entry
from LiteBuild.schema import YAMLSection

ReportWriter = Union[MarkdownWriter, HtmlWriter]
LOGGER = logging.getLogger(__name__)



class BuildReporter:
    """Describe the configured LiteBuild workflow without executing its steps.

    DOCS provides optional report-only metadata. It does not alter execution
    order, dependencies, source paths or freshness checks.

    Configuration:
        GROUPS: Named workflow documentation groups. Mapping order controls
            presentation; groups are not sequential execution phases.
        DESCRIPTION: Optional nonempty explanation of a documentation group's
            responsibility in the workflow report.
        RENDER_DOC: Optional reference to separate render-process documentation,
            displayed in the workflow report.
    """

    def __init__(self, config: Dict):
        self.config = config

    @staticmethod
    def _create_writer(output_format: str, title: str) -> ReportWriter:
        fmt = output_format.lower()
        if fmt in ("markdown", "md"):
            return MarkdownWriter()
        if fmt == "html":
            return HtmlWriter(title=title)
        raise ValueError(f"Unsupported report format: {output_format!r}")

    @staticmethod
    def _build_mermaid_source(graph: nx.DiGraph) -> str:
        """Represent the actual configured DAG using Mermaid-safe node identifiers.

        Args:
            graph: Directed producer-to-consumer dependency graph from BuildPlanner.

        Returns:
            Mermaid source preserving the graph's nodes and directed edges.
        """
        if not graph.nodes:
            return 'flowchart TD\n    empty["No steps defined"]'

        identifiers = {node: f"n{index}" for index, node in enumerate(graph.nodes)}
        lines = ["flowchart TD"]
        for node, identifier in identifiers.items():
            # Mermaid labels are quoted; escaping prevents punctuation in YAML
            # step names from changing the diagram syntax.
            label = str(node).replace("&", "&amp;").replace('"', "&quot;")
            category = "root" if graph.in_degree(node) == 0 else "process"
            lines.append(f'    {identifier}["{label}"]:::{category}')
        for source, target in graph.edges:
            lines.append(f"    {identifiers[source]} --> {identifiers[target]}")
        lines.append("    classDef root fill:#d4edda,stroke:#155724,color:#155724")
        lines.append("    classDef process fill:#e2e3e5,stroke:#383d41,color:#383d41")
        return "\n".join(lines)

    @staticmethod
    def _group_dependency_graph(graph: nx.DiGraph) -> nx.DiGraph:
        """Contract the configured step DAG into its cross-group dependencies.

        Groups are the prefixes before the first hyphen in each step name.
        No connections are invented: each group edge comes from a real
        producer-consumer edge in the planner's DAG.

        Args:
            graph: Fully resolved step dependency DAG.

        Returns:
            A directed graph whose vertices are the participating groups.
        """
        grouped = nx.DiGraph()
        for node in graph.nodes:
            grouped.add_node(str(node).partition("-")[0])
        for source, target in graph.edges:
            source_group = str(source).partition("-")[0]
            target_group = str(target).partition("-")[0]
            if source_group != target_group:
                grouped.add_edge(source_group, target_group)
        return grouped

    @staticmethod
    def _load_command_help() -> tuple[Mapping[str, str], Mapping[str, type]]:
        """Read GeoRasterTools' generated help and authoritative CLI registry.

        The report contains no handwritten command descriptions or command-name
        mapping. Missing optional documentation does not block configuration
        reporting; the exact configured command is still displayed.

        Returns:
            Documentation dictionary and CLI-name-to-class registry.
        """
        try:
            from GeoRasterTools.commands import REGISTERED_COMMANDS
            catalog = files("GeoRasterTools").joinpath("resources", "help.json")
            if not catalog.is_file():
                LOGGER.warning("GeoRasterTools command-help catalog is unavailable: %s", catalog)
                return {}, REGISTERED_COMMANDS
            data = json.loads(catalog.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not all(
                isinstance(key, str) and isinstance(value, str)
                for key, value in data.items()
            ):
                raise ValueError("GeoRasterTools help.json must map strings to strings")
            return data, REGISTERED_COMMANDS
        except (ImportError, ModuleNotFoundError, OSError, ValueError) as exc:
            LOGGER.warning("GeoRasterTools command documentation unavailable: %s", exc)
            return {}, {}

    @staticmethod
    def _configured_command_help(
        command: str,
        catalog: Mapping[str, str],
        registry: Mapping[str, type],
    ) -> tuple[str, str, list[tuple[str, str]]] | None:
        """Find catalog text for a configured geo-raster command and its options.

        Args:
            command: Fully expanded command string from BuildPlanner.
            catalog: Existing package help.json entries.
            registry: Existing GeoRasterTools command-class registry.

        Returns:
            CLI command name, class documentation, and documented options
            actually present in the configuration, or None if unsupported.
        """
        try:
            tokens = shlex.split(command)
        except ValueError:
            return None
        if len(tokens) < 2 or Path(tokens[0]).name != "geo-raster":
            return None
        command_name = tokens[1]
        command_class = registry.get(command_name)
        if command_class is None:
            return None
        prefix = f"commands.{command_class.__name__}"
        description = catalog.get(prefix)
        if not description:
            return None

        # Argparse is the authoritative source for aliases and destinations;
        # e.g., '-r' maps to 'resampling' for create_mbtiles.
        parser = argparse.ArgumentParser(add_help=False)
        try:
            command_class.add_arguments(parser)
        except (ImportError, OSError, ValueError, TypeError) as exc:
            LOGGER.warning("Unable to inspect arguments for %s: %s", command_name, exc)
            return command_name, description, []

        documented: list[tuple[str, str]] = []
        seen: set[str] = set()
        for token in tokens[2:]:
            if not token.startswith("-"):
                continue
            option = token.split("=", 1)[0]
            action = parser._option_string_actions.get(option)
            if action is None or action.dest in seen:
                continue
            help_text = catalog.get(f"{prefix}.Configuration.{action.dest}")
            if help_text:
                documented.append((option, help_text))
                seen.add(action.dest)
        return command_name, description, documented

    @staticmethod
    def _format_help_inline(writer: ReportWriter, content: str) -> tuple:
        """Render RST inline literals using the output writer's native code style.

        Griffe catalogs retain reStructuredText double-backtick literals. The
        report writers produce Markdown or HTML, so passing these unchanged
        displays doubled backticks instead of formatted inline code.

        Args:
            writer: Active Markdown or HTML report writer.
            content: Catalog text that may contain RST inline literals.

        Returns:
            Ordered plain-text and writer-native inline fragments. Keeping the
            fragments separate lets HtmlWriter handle its _HtmlFragment objects
            without an invalid string join.
        """
        fragments = re.split(r"``([^`\n]+)``", content)
        return tuple(
            writer.code(fragment) if index % 2 else fragment
            for index, fragment in enumerate(fragments)
        )

    @classmethod
    def _append_command_help(
        cls,
        writer: ReportWriter,
        command: str,
        catalog: Mapping[str, str],
        registry: Mapping[str, type],
    ) -> None:
        """Include only package-authored help for the configured command/options."""
        help_entry = cls._configured_command_help(command, catalog, registry)
        if help_entry is None:
            return
        command_name, description, parameters = help_entry
        writer.line(writer.bold(f"Command reference: geo-raster {command_name}"))
        writer.paragraph(*cls._format_help_inline(writer, description))
        if parameters:
            writer.line(writer.bold("Configured option help"))
            writer.bullet_list([
                (writer.code(option), ": ", *cls._format_help_inline(writer, explanation))
                for option, explanation in parameters
            ])

    def generate_mermaid_diagram(self, graph: nx.DiGraph) -> str:
        """Creates a fenced Mermaid block for Markdown compatibility."""
        writer = MarkdownWriter()
        writer.mermaid_diagram(self._build_mermaid_source(graph))
        return writer.render().strip()

    @staticmethod
    def _format_file_size(size_bytes: int) -> str:
        """Return a compact human-readable file size."""
        units = ("B", "KB", "MB", "GB", "TB")
        size = float(size_bytes)

        for unit in units:
            if size < 1024.0 or unit == units[-1]:
                if unit == "B":
                    return f"{int(size)} {unit}"
                return f"{size:.1f} {unit}"
            size /= 1024.0

        return f"{size_bytes} B"

    @classmethod
    def _append_paths(cls, writer: ReportWriter, paths: list[str]) -> None:
        """Append sorted source paths grouped by directory with file metadata."""
        groups: list[list[tuple]] = []
        previous_dir = None

        for path_string in sorted(paths):
            path = Path(path_string)
            current_dir = str(path.parent)

            if previous_dir is None or current_dir != previous_dir:
                groups.append([])

            if path.is_file():
                stat = path.stat()
                modified = datetime.fromtimestamp(stat.st_mtime).strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
                size = cls._format_file_size(stat.st_size)
                groups[-1].append(
                    (writer.code(path_string), f" — {size}; modified {modified}")
                )
            else:
                groups[-1].append((writer.code(path_string),))

            previous_dir = current_dir

        for group in groups:
            writer.bullet_list(group)

    @classmethod
    def _append_provenance_group(
        cls,
        writer: ReportWriter,
        entry,
        paths: list[str],
    ) -> None:
        """Append one resolved provenance entry and its source files."""
        writer.header(4, entry.name)
        writer.paragraph(entry.description)

        if entry.attribution:
            writer.paragraph(writer.bold("Attribution"), f" {entry.attribution}")

        if entry.citation:
            writer.paragraph(writer.bold("Citation"), f" {entry.citation}")

        writer.line(writer.bold("Files"))
        cls._append_paths(writer, paths)

    def _append_provenance(
        self,
        writer: ReportWriter,
        command_map: Dict,
        context: Dict,
    ) -> None:
        """Append provenance derived from the resolved workflow."""
        provenance_config = self.config.get(YAMLSection.PROVENANCE, {})
        analysis = analyze_provenance(
            command_map,
            provenance_config,
            context,
        )

        if analysis.ambiguous:
            details = []
            for ambiguity in analysis.ambiguous:
                matches = ", ".join(
                    entry.name for entry in ambiguity.matches
                )
                details.append(f"  {ambiguity.path}: {matches}")

            raise ValueError(
                "Ambiguous provenance declarations:\n"
                + "\n".join(details)
            )

        writer.header(2, "Provenance")

        data_groups = group_sources_by_entry(analysis.data_sources)
        config_groups = group_sources_by_entry(analysis.config_sources)

        if data_groups:
            writer.header(3, "Data Sources")
            for entry, paths in data_groups:
                self._append_provenance_group(writer, entry, paths)

        if config_groups:
            writer.header(3, "Config Sources")
            for entry, paths in config_groups:
                self._append_provenance_group(writer, entry, paths)

        if analysis.missing:
            writer.header(3, "Missing Provenance")
            self._append_paths(writer, analysis.missing)

        if not data_groups and not config_groups and not analysis.missing:
            writer.paragraph(writer.italic("No provenance sources."))

        writer.horizontal_rule()

    @staticmethod
    def _documentation_groups(
        build_order: list[str], docs: Mapping,
    ) -> tuple[dict[str, list[str]], list[str]]:
        """Group DAG-ordered steps using the YAML documentation declaration order.

        Args:
            build_order: Topologically sorted step identifiers for this profile.
            docs: Optional documentation configuration.

        Returns:
            Grouped step identifiers and ordered group names. An empty group
            name represents steps without a group prefix.
        """
        groups: dict[str, list[str]] = defaultdict(list)
        for step in build_order:
            prefix, separator, _ = step.partition("-")
            groups[prefix if separator else ""].append(step)

        declared = docs.get("GROUPS", {})
        ordered = [name for name in declared if name in groups]
        ordered.extend(sorted((name for name in groups if name and name not in declared), key=str.casefold))
        if "" in groups:
            ordered.append("")
        return dict(groups), ordered

    @classmethod
    def _append_step_details(
        cls,
        writer: ReportWriter,
        node_name: str,
        cmd_data: Dict,
        step_def: Dict,
        *,
        grouped: bool,
        catalog: Mapping[str, str],
        registry: Mapping[str, type],
    ) -> None:
        """Present YAML step intent, resolved configuration, and catalog help."""
        rule_name = step_def.get("RULE", {}).get("NAME")
        writer.header(4 if grouped else 3, node_name)

        if "DESCRIPTION" in step_def:
            writer.blockquote(step_def["DESCRIPTION"])
        else:
            writer.paragraph(
                writer.italic("Executes rule: ", writer.code(str(rule_name)))
            )

        if cmd_data["input_files"]:
            writer.line(writer.bold("Inputs"))
            writer.bullet_list([writer.code(path) for path in cmd_data["input_files"]])

        writer.paragraph(writer.bold("Output"), " ", writer.code(cmd_data["output"]))
        writer.line(writer.bold("Command"))
        writer.code_block(cmd_data["cmd_string"])
        cls._append_command_help(writer, cmd_data["cmd_string"], catalog, registry)

    def describe_workflow(
        self,
        profile_name: str,
        output_format: str,
    ) -> str:
        """Generates a workflow report in the requested format ('markdown' or 'html')."""
        timestamp = datetime.now().strftime("%Y-%m-%d %H:%M")
        project_cfg = self.config.get(YAMLSection.PROJECT, {})
        project_name = project_cfg.get("NAME", "LiteBuild Project")
        title = f"{project_name} — Pipeline Configuration Guide"

        writer = self._create_writer(
            output_format,
            title=f"{title} ({profile_name})",
        )

        # Resolve the complete workflow without running freshness checks.
        # Reporting needs the resolved command map and variable context, but it
        # remains available even when provenance coverage is incomplete.
        planner = BuildPlanner(self.config, {})
        command_map, graph, context = (
            planner._generate_command_map_graph_and_context(
                profile_name,
                None,
            )
        )

        if not command_map:
            writer.header(1, title)
            writer.paragraph("No steps defined for this profile.")
            return writer.render()

        build_order = list(nx.topological_sort(graph))
        final_step = build_order[-1]
        final_output = command_map[final_step]["output"]

        # --- HEADER ---
        writer.header(1, title)
        writer.paragraph(
            "LiteBuild pipeline configuration reference"
        )
        writer.line(writer.bold("Profile"), " ", writer.code(profile_name))
        writer.line(writer.bold("Document generated"), " ", timestamp)
        writer.horizontal_rule()

        # --- DESCRIPTION SECTION ---
        description_text = project_cfg.get("DESCRIPTION")
        if description_text:
            writer.header(2, "Description")
            writer.paragraph(description_text.strip())
            writer.horizontal_rule()

        # Documentation metadata affects presentation only. The build planner,
        # command map, dependency graph, paths, and provenance are unchanged.
        docs = self.config.get(YAMLSection.DOCS, {})
        declared_groups = docs.get("GROUPS", {})
        workflow_def = self.config.get("WORKFLOW", {})

        if docs:
            groups, group_order = self._documentation_groups(build_order, docs)
            described_groups = [
                name for name in group_order
                if name and declared_groups.get(name, {}).get("DESCRIPTION")
            ]
            if described_groups:
                writer.header(2, "Workflow Summary")
                writer.paragraph(
                    "The following groups describe workflow responsibilities, "
                    "not execution phases. Individual steps run according to "
                    "their DAG dependencies."
                )
                writer.bullet_list([
                    (
                        writer.bold(name),
                        f": {declared_groups[name]['DESCRIPTION'].strip()}",
                    )
                    for name in described_groups
                ])

            render_doc = docs.get("RENDER_DOC")
            if render_doc:
                writer.paragraph(
                    writer.bold("Render Process documentation"),
                    ": ", writer.code(render_doc),
                )

        # --- MERMAID DIAGRAM ---
        writer.header(2, "Dependency Overview")
        writer.paragraph(
            "Each arrow follows an actual configured dependency between steps "
            "in different groups; groups are not sequential execution phases."
        )
        writer.mermaid_diagram(self._build_mermaid_source(self._group_dependency_graph(graph)))
        writer.header(2, "Detailed Step Dependencies")
        writer.paragraph(
            "Full resolved producer-to-consumer DAG for the selected example profile."
        )
        writer.mermaid_diagram(self._build_mermaid_source(graph))

        # --- STEP DETAIL ---
        catalog, registry = self._load_command_help()

        writer.header(2, "Configured Workflow Steps")
        if docs:
            for group in group_order:
                if group:
                    writer.header(3, group)
                    description = declared_groups.get(group, {}).get("DESCRIPTION")
                    if description:
                        writer.paragraph(description.strip())
                for node_name in groups[group]:
                    self._append_step_details(
                        writer,
                        node_name,
                        command_map[node_name],
                        workflow_def.get(node_name, {}),
                        grouped=bool(group),
                        catalog=catalog,
                        registry=registry,
                    )
        else:
            # Preserve the legacy alphabetical presentation if DOCS is absent.
            previous_group = None
            for node_name in sorted(command_map, key=str.casefold):
                group, separator, _ = node_name.partition("-")
                if separator and (previous_group is None or group.casefold() != previous_group):
                    writer.header(3, group)
                previous_group = group.casefold() if separator else None
                self._append_step_details(
                    writer,
                    node_name,
                    command_map[node_name],
                    workflow_def.get(node_name, {}),
                    grouped=bool(separator),
                    catalog=catalog,
                    registry=registry,
                )

        writer.horizontal_rule()

        # --- PROVENANCE ---
        self._append_provenance(writer, command_map, context)

        return writer.render()