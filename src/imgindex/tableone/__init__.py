"""Load a collection, profile its columns, and build a table one."""

from imgindex.tableone.build import BuildResult, build_tables
from imgindex.tableone.config import (
    TableOneConfig,
    Variable,
    dump_config,
    load_config,
    resolve_config,
)
from imgindex.tableone.infer import draft_config
from imgindex.tableone.load import Collection, load_collection
from imgindex.tableone.normalise import Unmapped, apply_variables
from imgindex.tableone.profile import profile_collection, profile_frame, write_profile
from imgindex.tableone.render import render

__all__ = [
    "BuildResult",
    "Collection",
    "TableOneConfig",
    "Unmapped",
    "Variable",
    "apply_variables",
    "build_tables",
    "draft_config",
    "dump_config",
    "load_collection",
    "load_config",
    "profile_collection",
    "profile_frame",
    "render",
    "resolve_config",
    "write_profile",
]
