"""Index a NIfTI collection from a remote file listing."""

from imgindex.nifti.build import BuildError, BuildResult, build_index
from imgindex.nifti.config import CollectionConfig, load_config
from imgindex.nifti.listing import Listing, fetch_member, list_members
from imgindex.nifti.report import SpotCheck, render_report, run_spotcheck, write_report
from imgindex.nifti.write import write_collection

__all__ = [
    "BuildError",
    "BuildResult",
    "CollectionConfig",
    "Listing",
    "SpotCheck",
    "build_index",
    "fetch_member",
    "list_members",
    "load_config",
    "render_report",
    "run_spotcheck",
    "write_collection",
    "write_report",
]
