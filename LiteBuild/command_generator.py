import hashlib
import json
import re
import shlex
from typing import Any, List

from LiteBuild.build_logger import get_logger
from LiteBuild.namespace_resolver import NamespaceResolver


# command_generator.py

class CommandGenerator:
    """Configure the command that runs a workflow step.

    Use command templates to reference input files, outputs and parameters.
    Declared inputs may also be used solely to determine when a step needs
    rebuilding, without being passed to the command.

    Technical:
        Resolve LiteBuild workflow configuration into executable command specs.

        Command generation is intentionally quiet during normal operation. Invalid
        configuration or unresolved templates raise descriptive exceptions so the
        orchestration layer can log the failure once. The one non-fatal validation
        case is when declared inputs are used only for dependency/freshness tracking
        and are not consumed by the command string.

    Configuration:
        PARAMETERS: Command options keyed by their exact switch names without
            the leading dash. Top-level defaults are overridden by profile
            options, then by WORKFLOW step options. Null omits an option;
            normally true emits a flag, false omits it, and lists repeat the
            flag for each value. UNQUOTED_PARAMS overrides normal formatting.
        COMMAND: Required shell command template. Include ``{OUTPUT}`` and,
            when parameters are defined, ``{PARAMETERS}``. Named scalar INPUTS
            and REQUIRES references and OUTPUT are automatically shell-quoted;
            do not wrap these placeholders in additional quotes. Ordinary
            namespace substitutions are raw text and may require quoting.
        DASH: Prefix for parameter switch names, default ``-``. Some utilities
        use a single dash and some use double.  Set to ``--`` for double.
        UNQUOTED_PARAMS: List of parameter names whose values are inserted as
            raw shell text instead of normal quoting and flag formatting.
            Use only when the command deliberately requires multiple tokens.
        INPUT_STYLE: Formatting for input file collections: positional
            (default) or switch. Scalar named references are unaffected.
        INPUT_SWITCH_NAME: Required switch name when INPUT_STYLE is switch;
            emitted before each file in a collection.
        INPUT_QUOTED: Shell-quote each file in an input collection; defaults
            to true. Does not change automatic quoting of scalar references.
        NO_INPUTS: Suppress the warning for declared external inputs not
            referenced in COMMAND. Declared inputs still affect freshness.
    """

    class SafeFormatter(dict):
        """A dict subclass that returns the key itself if the key is missing."""

        def __missing__(self, key):
            return f"{{{key}}}"

    def __init__(self, parameters_config: dict, profile_config: dict):
        self.parameters_config = parameters_config
        self.profile_config = profile_config
        self.logger = get_logger()

    def generate_for_node(
            self, node_name: str, node_data: dict, context: dict, resolved_outputs: dict
    ) -> dict:
        late_bound_placeholders = ["{OUTPUT}", "{PARAMETERS}"]
        step_params = node_data.get("PARAMETERS", {})
        for key, value in step_params.items():
            for placeholder in late_bound_placeholders:
                if placeholder in str(value):
                    raise ValueError(
                        f"WORKFLOW step '{node_name}': placeholder '{placeholder}' "
                        "is not allowed inside the PARAMETERS block."
                    )

        final_params = self._merge_parameters(node_name, node_data, context)

        resolved_requires = {
            alias: resolved_outputs[producer]
            for alias, producer in node_data.get("REQUIRES", {}).items()
        }
        resolved_inputs = self._resolve_named_inputs(
            node_name, node_data.get("INPUTS", {}), context
        )
        # Every declared file participates in freshness checks, including
        # execution-only prerequisites not mentioned in RULE.COMMAND.
        all_resolved_inputs = list(dict.fromkeys([
            *(path for value in resolved_inputs.values()
              for path in (value if isinstance(value, list) else [value])),
            *resolved_requires.values(),
        ]))
        local_context = {
            **context, "REQUIRES": resolved_requires, "INPUTS": resolved_inputs,
        }
        command_template = node_data["RULE"]["COMMAND"]

        if "{OUTPUT}" not in command_template:
            raise ValueError(
                f"WORKFLOW step '{node_name}': command template is missing required "
                "{OUTPUT} placeholder."
            )

        # The command may consume only a subset of named dependencies;
        # other declarations remain valid DAG/freshness prerequisites.
        referenced_names = re.findall(r"(?<!\$)\{(?:REQUIRES|INPUTS)\.([a-z][a-z0-9_]*)\}", command_template)
        if (resolved_inputs and not referenced_names
                and not node_data["RULE"]["NO_INPUTS"]):
            self.logger.warning(
                f"WORKFLOW step '{node_name}' declares INPUTS but does not directly "
                "reference them in RULE.COMMAND; they remain freshness dependencies."
            )

        if final_params and "{PARAMETERS}" not in command_template:
            raise ValueError(
                f"WORKFLOW step '{node_name}': parameters are defined but the command "
                "template does not contain {PARAMETERS}."
            )

        resolved_output_file = self._resolve_nested_template(node_name, node_data["OUTPUT"],
                                                             context)
        resolved_outputs[node_name] = resolved_output_file

        # Diagnostic identities only: neither input nor parameter hash should
        # independently determine whether a step needs rebuilding.
        template_hash = self._get_hash(command_template)
        inputs_hash = self._get_hash(sorted(all_resolved_inputs))
        params_hash = self._get_hash(final_params)

        local_context["OUTPUT"] = resolved_output_file
        command_str = self._build_command_string(node_name, rule_data=node_data["RULE"],
            output=resolved_output_file, params=final_params, context=local_context)

        # The final expanded command is the executable operation. Its hash is
        # the sole command-identity check used to trigger a rebuild; the template
        # alone cannot detect profile/parameter substitutions.
        command_hash = self._get_hash(command_str)

        return {
            "cmd_string": command_str,
            "command_template": command_template,
            "expanded_command": command_str,
            "input_files": all_resolved_inputs,
            "requires": resolved_requires,
            "output": resolved_output_file,
            "hashes": {
                "command": command_hash,
                "template": template_hash,
                "inputs": inputs_hash,
                "params": params_hash,
            },
        }

    def _merge_parameters(self, node_name: str, node_data: dict, context: dict) -> dict:
        """Merge parameters using the WORKFLOW step ID as the sole namespace."""
        default_params = self.parameters_config.get(node_name, {})
        profile_params = self.profile_config.get("PARAMETERS", {}).get(node_name, {})
        workflow_params = node_data.get("PARAMETERS", {})

        merged = {**default_params, **profile_params, **workflow_params}
        return self._resolve_nested_template(node_name, merged, context)

    def _resolve_named_inputs(
            self, node_name: str, templates: dict, context: dict
    ) -> dict[str, str | list[str]]:
        """Resolve external input bindings independently of mapping order.

        ``{INPUT_FILES}`` remains the profile-supplied file collection and
        must be the whole binding value, not part of another path.

        Args:
            node_name: Receiving workflow step identifier.
            templates: Named input templates from ``WORKFLOW.INPUTS``.
            context: Resolved project, directory, variable, and build context.

        Returns:
            Alias-to-path mappings; profile input collections remain lists.
        """
        resolved = {}
        for alias, template in templates.items():
            if template == "{INPUT_FILES}":
                resolved[alias] = list(context.get("INPUT_FILES", []))
            else:
                item = self._resolve_nested_template(node_name, template, context)
                if not isinstance(item, str):
                    raise ValueError(
                        f"WORKFLOW.{node_name}.INPUTS.{alias} must resolve to a path."
                    )
                resolved[alias] = item
        return resolved

    def _build_command_string(
            self, node_name: str, rule_data: dict, output: str, params: dict,
            context: dict
    ) -> str:
        template = rule_data["COMMAND"]

        params_str = self._format_shell_params(
            params, rule_data.get("DASH", "-"), rule_data.get("UNQUOTED_PARAMS", [])
        )

        named_references = {"REQUIRES": context["REQUIRES"], "INPUTS": context["INPUTS"]}

        def expand_named_reference(match: re.Match) -> str:
            section, alias = match.group(1), match.group(2)
            values = named_references[section]
            if alias not in values:
                raise ValueError(
                    f"WORKFLOW.{node_name}.RULE.COMMAND: undefined reference "
                    f"{{{section}.{alias}}}."
                )
            paths = values[alias]
            if isinstance(paths, list):
                if section != "INPUTS":
                    raise ValueError(f"WORKFLOW.{node_name}: unexpected list REQUIRES.{alias}.")
                return self._format_inputs_string(rule_data, paths)
            return shlex.quote(str(paths))

        # Resolve ordinary namespace expressions separately from complete shell
        # arguments so inserted filenames are never reinterpreted as templates.
        argument_pattern = re.compile(
            r"(?<!\$)\{(?:(REQUIRES|INPUTS)\.([a-z][a-z0-9_]*)|(OUTPUT|PARAMETERS))\}"
        )
        resolver = NamespaceResolver(context)
        location = f"WORKFLOW.{node_name}.RULE.COMMAND"
        command_fields = {"OUTPUT": shlex.quote(output), "PARAMETERS": params_str}
        parts = []
        offset = 0
        for match in argument_pattern.finditer(template):
            parts.append(resolver.resolve(template[offset:match.start()], location=location))
            parts.append(command_fields[match.group(3)] if match.group(3)
                         else expand_named_reference(match))
            offset = match.end()
        parts.append(resolver.resolve(template[offset:], location=location))
        resolved_command = "".join(parts).strip()

        try:
            shlex.split(resolved_command)
        except ValueError as e:
            raise ValueError(
                f"WORKFLOW step '{node_name}': generated command is not valid shell syntax.\n"
                f"  Error: {e}\n"
                f"  Generated command: {resolved_command}\n"
                f"  Command template: {template}"
            ) from e
        return resolved_command

    def _format_inputs_string(self, rule_data: dict, inputs: List[str]) -> str:
        style = rule_data.get('INPUT_STYLE', 'positional')
        quoted = rule_data.get('INPUT_QUOTED', True)
        formatted_inputs = [shlex.quote(f) if quoted else f for f in inputs]
        if style == 'positional':
            return " ".join(formatted_inputs)
        if style == 'switch':
            switch = rule_data.get('INPUT_SWITCH_NAME')
            if not switch:
                raise ValueError(
                    "RULE must define 'INPUT_SWITCH_NAME' when using 'switch' INPUT_STYLE.")
            parts = []
            for f in formatted_inputs:
                parts.extend([switch, f])
            return " ".join(parts)
        return ""

    @staticmethod
    def _format_shell_params(
            params_dict: dict, dash_style: str, unquoted_params: List[str]
    ) -> str:
        flags = []
        for key, value in params_dict.items():
            if value is None:
                continue
            flag = f"{dash_style}{key}"
            if key in unquoted_params:
                flags.extend([flag, str(value)])
            elif isinstance(value, bool):
                if value:
                    flags.append(shlex.quote(flag))
            elif isinstance(value, list):
                for item in value:
                    flags.extend([shlex.quote(flag), shlex.quote(str(item))])
            else:
                flags.extend([shlex.quote(flag), shlex.quote(str(value))])
        return " ".join(flags)

    def _resolve_nested_template(self, node_name: str, data: Any, context: dict) -> Any:
        """Resolve namespaces and step-local input bindings in nested values."""
        if isinstance(data, str) and data in {"{OUTPUT}", "{PARAMETERS}"}:
            return data
        resolved = NamespaceResolver(context).resolve(
            data, location=f"WORKFLOW.{node_name}"
        )
        if isinstance(resolved, list):
            flattened = []
            for item in resolved:
                if isinstance(item, list):
                    flattened.extend(item)
                else:
                    flattened.append(item)
            return flattened
        return resolved

    @staticmethod
    def _get_hash(data: Any) -> str:
        canonical_string = json.dumps(data, sort_keys=True)
        return hashlib.sha256(canonical_string.encode('utf-8')).hexdigest()

    @staticmethod
    def _raise_formatting_error(
            e: ValueError, node_name: str, original_template: str, current_state: str = None
            ):
        """Translate Python formatting errors into useful configuration errors."""
        msg = str(e)

        if "Invalid format specifier" in msg:
            explanation = (
                "The command template contains an invalid placeholder format. "
                "A colon ':' appears inside a curly-brace expression."
            )
        elif "Unmatched" in msg:
            explanation = (
                "The command template contains unbalanced curly braces."
            )
        elif "KeyError" in msg:
            explanation = (
                "The command references a template variable that does not exist."
            )
        else:
            explanation = "LiteBuild could not process the command template."

        report = (
            f"WORKFLOW step '{node_name}': invalid command template.\n"
            f"  {explanation}\n"
            f"  Original template: \"{original_template}\""
        )

        if current_state and current_state != original_template:
            report += f"\n  Processed state: \"{current_state}\""

        report += f"\n  Python error: {msg}"

        raise ValueError(report) from e
