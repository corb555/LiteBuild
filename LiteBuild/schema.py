# schema.py
# LiteBuild Config Schema
from difflib import get_close_matches
from enum import StrEnum
import re

from cerberus import Validator


class YAMLSection(StrEnum):
    """Define the top-level sections of a LiteBuild configuration.

    PROJECT identifies the build and its default target; DIR and VARS supply
    named template values. WORKFLOW defines the dependency graph, PARAMETERS
    supplies command options, and PROFILES specializes the build for each area.
    PROFILE_GROUPS selects batches of profiles. PROVENANCE and DOCS describe
    source ownership and workflow presentation.

    Configuration:
        NAME: Required project name, used to identify the build.
        DESCRIPTION: Required project description for workflow reports.
        TARGET_STEP: Default final WORKFLOW step ID. The selected target and
            its transitive prerequisites determine the execution subgraph.
        PROVENANCE_CHECK: Missing source provenance policy: off (default),
            warn, or fail. Ambiguous matches are invalid regardless of policy.
        GENERATE_WORKFLOW_MARKDOWN: Optional boolean, default false. Accepted
            by the schema but not consumed by the current LiteBuild engine.
        GENERATE_PROVENANCE_JSON: Optional boolean, default false. Accepted
            by the schema but not consumed by the current LiteBuild engine.
    """
    PROJECT = "PROJECT"
    DOCS = "DOCS"
    DIR = "DIR"
    VARS = "VARS"
    PARAMETERS = "PARAMETERS"
    PROFILE_GROUPS = "PROFILE_GROUPS"
    PROFILES = "PROFILES"
    PROVENANCE = "PROVENANCE"
    WORKFLOW = "WORKFLOW"


# Step IDs may be PascalCase or PascalCase-PascalCase.
_STEP_ID_PATTERN = re.compile(r"^[A-Z][A-Za-z0-9]*(?:-[A-Z][A-Za-z0-9]*)?$")


# --- Custom Validator - ensures Case rules for names ---
class LiteBuildValidator(Validator):
    """
    A custom Cerberus Validator that enforces LiteBuild's naming conventions
    and the use of WORKFLOW step IDs as the canonical step identity.
    """

    def _check_with_pascalcase(self, field, value):
        """
        Validate a step ID in PascalCase or PascalCase-PascalCase.

        This check is shared by WORKFLOW keys, REQUIRES, and TARGET_STEP.
        """
        if not _STEP_ID_PATTERN.fullmatch(value):
            self._error(field, "must be PascalCase or PascalCase-PascalCase "
                               "(e.g., CombineLayers or Dem-Canonical); no underscores.")

    def _check_with_profile_name(self, field, value):
        """
        Validate a LiteBuild profile name.

        Profile names must begin with a letter or digit. A leading underscore is
        reserved for LiteBuild-managed state contexts such as ``_default``.
        """
        if not re.fullmatch(r'^[A-Za-z0-9][A-Za-z0-9._-]*$', value):
            self._error(
                field,
                "must begin with a letter or digit and may contain only letters, "
                "digits, '.', '-', and '_'. Names beginning with '_' are reserved "
                "by LiteBuild."
            )

    def _check_with_parameter_step_ids(self, field, value):
        """
        Validate PARAMETERS keys against the canonical WORKFLOW step IDs.

        The key under WORKFLOW is the sole LiteBuild step identifier. The same
        exact, case-sensitive identifier must be used by both top-level
        PARAMETERS and profile PARAMETERS.
        """
        root_document = getattr(self, "root_document", self.document)
        workflow = root_document.get("WORKFLOW", {}) if isinstance(root_document, dict) else {}

        for step_id in value.keys():
            if not _STEP_ID_PATTERN.fullmatch(step_id):
                self._error(
                    field,
                    f"PARAMETERS key '{step_id}' must be a WORKFLOW step ID in "
                    "PascalCase or PascalCase-PascalCase "
                    "(e.g., CreateDEM or Dem-Canonical)."
                )
                continue

            # If WORKFLOW is present, require an exact match. Avoid inventing
            # aliases or performing case/name normalization.
            if workflow and step_id not in workflow:
                nearest = get_close_matches(step_id, workflow.keys(), n=1, cutoff=0.7)
                suggestion = f" Did you mean '{nearest[0]}'?" if nearest else ""
                self._error(
                    field,
                    f"PARAMETERS key '{step_id}' does not match any WORKFLOW step ID."
                    f"{suggestion}"
                )


    def _check_with_provenance_source(self, field, value):
        """Validate that a provenance item has exactly one source selector."""
        selectors = [name for name in ("INPUT", "CONFIG") if name in value]

        if len(selectors) != 1:
            self._error(
                field,
                "must contain exactly one of INPUT or CONFIG."
            )


# Parameter Section
# PARAMETERS namespaces use the exact WORKFLOW step ID.
parameter_set_schema = {
    'type': 'dict', 'valuesrules': {
        'type': ['string', 'number', 'boolean', 'list'], 'schema': {'type': 'string'},
        'nullable': True
    }
}

# Variables may also contain structured application-owned configuration.
# NamespaceResolver still requires scalar values for template substitution.
variable_value_schema = {
    'nullable': True,
    'anyof': [
        {'type': ['string', 'number', 'boolean']},
        {'type': 'list', 'schema': {'type': 'string'}},
        {'type': 'dict'},
    ],
}

# Rule Section
# The WORKFLOW mapping key is the sole step ID. RULE.NAME is intentionally not
# supported; RULE contains only command-generation behavior.
templated_rule_schema = {
    'DASH': {'type': 'string', 'default': '-'}, 'COMMAND': {'type': 'string', 'required': True},
    'UNQUOTED_PARAMS': {'type': 'list', 'schema': {'type': 'string'}, 'default': []},

    'INPUT_STYLE': {
        'type': 'string', 'allowed': ['positional', 'switch'], 'default': 'positional'
    }, 'INPUT_SWITCH_NAME': {'type': 'string'},  # e.g., --file, -i
    'INPUT_QUOTED': {'type': 'boolean', 'default': True},
    'NO_INPUTS': {'type': 'boolean', 'default': False}
}

# Provenance Section
provenance_entry_schema = {
    'type': 'dict',
    'schema': {
        'INPUT': {
            'type': 'string',
            'empty': False,
            'excludes': 'CONFIG',
        },
        'CONFIG': {
            'type': 'string',
            'empty': False,
            'excludes': 'INPUT',
        },
        'DESCRIPTION': {
            'type': 'string',
            'required': True,
            'empty': False,
        },
        'ATTRIBUTION': {
            'type': 'string',
            'required': False,
            'empty': False,
        },
        'CITATION': {
            'type': 'string',
            'required': False,
            'empty': False,
        },
    },
    'allow_unknown': False,
    'check_with': 'provenance_source',
}


# Workflow Section
workflow_step_schema = {
    'RULE': {
        'type': 'dict',
        'required': True,
        'schema': templated_rule_schema,
        'allow_unknown': False,
    },
    'DESCRIPTION': {'type': 'string', 'required': False},
    'OUTPUT': {'type': 'string', 'required': True}, 'ENABLED': {'type': 'boolean', 'default': True},
    'REQUIRES': {
        'type': 'dict',
        'keysrules': {'type': 'string', 'regex': r'^[a-z][a-z0-9_]*$'},
        'valuesrules': {'type': 'string', 'check_with': 'pascalcase'},
        'default': {}, 'meta': {'references': 'WORKFLOW'},
    }, 'INPUTS': {
        'type': 'dict',
        'keysrules': {'type': 'string', 'regex': r'^[a-z][a-z0-9_]*$'},
        'valuesrules': {'type': 'string', 'empty': False},
        'default': {},
    }, 'PARAMETERS': {**parameter_set_schema, 'default': {}}
}

# Optional report-only documentation. Mapping order controls group presentation;
# no group metadata participates in workflow execution.
docs_group_schema = {
    'type': 'dict',
    'schema': {
        'DESCRIPTION': {'type': 'string', 'required': False, 'empty': False},
    },
    'allow_unknown': False,
}

# Top Level Section
BUILD_SCHEMA = {
    'config_type': {'type': 'string', 'required': True, 'allowed': ["LiteBuild"]},
    'PROJECT': {
        'type': 'dict', 'schema': {
            'NAME': {'type': 'string', 'required': True, 'empty': False},
            'DESCRIPTION': {'type': 'string', 'required': True},
            'TARGET_STEP': {'type': 'string', 'required': True},
            'PROVENANCE_CHECK': {
                'type': 'string',
                'allowed': ['off', 'warn', 'fail'],
                'default': 'off',
            },
            'GENERATE_WORKFLOW_MARKDOWN': {
                'type': 'boolean',
                'default': False,
            },
            'GENERATE_PROVENANCE_JSON': {
                'type': 'boolean',
                'default': False,
            },
        }, 'default': {}
    }, 'DOCS': {
        'type': 'dict',
        'required': False,
        'schema': {
            'RENDER_DOC': {'type': 'string', 'required': False, 'empty': False},
            'GROUPS': {
                'type': 'dict',
                'keysrules': {'type': 'string', 'regex': r'^[A-Z][A-Za-z0-9]*$'},
                'valuesrules': docs_group_schema,
            },
        },
        'allow_unknown': False,
    }, 'DIR': {
        'type': 'dict',
        'keysrules': {'type': 'string', 'regex': r'^[A-Z][A-Z0-9_]*$'},
        'valuesrules': {'type': 'string'},
        'default': {},
    }, 'VARS': {
        'type': 'dict',
        'keysrules': {'type': 'string', 'regex': r'^[A-Z][A-Z0-9_]*$'},
        'valuesrules': variable_value_schema,
        'default': {},
    }, 'PARAMETERS': {
        'type': 'dict', 'valuesrules': parameter_set_schema, 'check_with': 'parameter_step_ids',
        'default': {},
    },

    'PROVENANCE': {
        'type': 'dict',
        'valuesrules': provenance_entry_schema,
        'default': {},
    },

    'PROFILES': {
        'type': 'dict',
        'keysrules': {'type': 'string', 'check_with': 'profile_name'},
        'valuesrules': {
            'type': 'dict', 'schema': {
                'DIR': {
                    'type': 'dict',
                    'schema': {'INPUT': {'type': 'string'}},
                },
                'INPUT_FILES': {'type': 'list', 'schema': {'type': 'string'}, 'required': False},
                # Profile-specific project variables override only the matching
                # global VARS names; other profile settings remain unchanged.
                'VARS': {
                    'type': 'dict',
                    'keysrules': {'type': 'string', 'regex': r'^[A-Z][A-Z0-9_]*$'},
                    'valuesrules': variable_value_schema,
                    'default': {},
                },
                'PARAMETERS': {
                    'type': 'dict', 'valuesrules': parameter_set_schema,
                    'check_with': 'parameter_step_ids', 'default': {}
                }
            }
        }, 'default': {}
    }, 'PROFILE_GROUPS': {
        'type': 'dict', 'required': False, 'valuesrules': {
            # Each value under PROFILE_GROUPS must be a list of strings
            'type': 'list', 'schema': {'type': 'string', 'empty': False},
            'meta': {'references': 'PROFILES'}
        }, 'default': {}
    }, 'WORKFLOW': {
        'type': 'dict', 'required': True,
        'keysrules': {'type': 'string', 'check_with': 'pascalcase'},
        'valuesrules': {'type': 'dict', 'schema': workflow_step_schema}
    }
}
