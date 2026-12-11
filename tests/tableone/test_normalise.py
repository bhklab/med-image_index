"""Value maps, modality filters, and high-cardinality folding."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
import yaml

from imgindex.tableone.config import Variable
from imgindex.tableone.load import load_collection
from imgindex.tableone.normalise import Folded, Unmapped, apply_variables, fold_levels

REPO = Path(__file__).resolve().parents[2]


def test_inline_map_matches_case_insensitively(maps_root: Path) -> None:
    collection = load_collection(maps_root, "TinyMaps")
    variable = Variable(
        source="PatientSex",
        as_="Sex",
        type="categorical",
        map={"M": "Male", "FEMALE": "Female", "O": "Other"},
    )
    out, unmapped = apply_variables(collection.units, [variable], REPO)
    sexes = _by_sample(collection.units, out, "Sex")

    assert sexes["s0"] == "Male"
    assert sexes["s2"] == "Female"
    assert sexes["s3"] == "Other"
    assert sexes["s5"] == "Male"
    assert pd.isna(sexes["s4"])
    assert unmapped == [Unmapped("Sex", "X", 1)]
    assert sexes["s1"] == "X"


def _fixture_maps(root: Path) -> Path:
    """Shared maps owned by the test, so curating the real ones can't break it."""
    maps = root / "tableone" / "maps"
    maps.mkdir(parents=True)
    (maps / "sex.yaml").write_text(
        "values:\n  Male: [M, m, male]\n  Female: [F, f, female]\n"
        "  Other: [O, other]\nunmapped: error\n",
        encoding="utf-8",
    )
    (maps / "manufacturer.yaml").write_text(
        "values:\n  Siemens: [SIEMENS, Siemens Healthineers]\n"
        "  GE Healthcare: [GE MEDICAL SYSTEMS]\n  Toshiba: [TOSHIBA]\n"
        "  Canon Medical Systems: [Canon Medical Systems]\nunmapped: keep\n",
        encoding="utf-8",
    )
    return root


def test_shared_maps_keep_unknown_manufacturers(
    maps_root: Path, tmp_path: Path
) -> None:
    repo = _fixture_maps(tmp_path / "repo")
    collection = load_collection(maps_root, "TinyMaps")
    variables = [
        Variable(source="PatientSex", as_="Sex", type="categorical", map="sex"),
        Variable(
            source="Manufacturer",
            as_="Manufacturer",
            type="categorical",
            map="manufacturer",
        ),
    ]
    out, unmapped = apply_variables(collection.units, variables, repo)
    sexes = _by_sample(collection.units, out, "Sex")
    makers = _by_sample(collection.units, out, "Manufacturer")

    assert sexes["s0"] == "Male"
    assert sexes["s2"] == "Female"
    assert sexes["s3"] == "Other"
    assert sexes["s5"] == "Male"
    assert pd.isna(sexes["s4"])
    assert makers["s0"] == "Siemens"
    assert makers["s1"] == "Acme"
    assert makers["s2"] == "GE Healthcare"
    assert makers["s3"] == "Toshiba"
    assert makers["s4"] == "Canon Medical Systems"
    assert makers["s5"] == "Siemens"
    assert makers["s3"] != makers["s4"]
    assert unmapped == [Unmapped("Sex", "X", 1)]


def test_unmapped_keep_and_other(maps_root: Path, tmp_path: Path) -> None:
    collection = load_collection(maps_root, "TinyMaps")
    variable = Variable(
        source="Manufacturer",
        as_="Manufacturer",
        type="categorical",
        map="vendor",
    )

    _write_map(tmp_path, "keep", {"Siemens": ["SIEMENS"]})
    kept, unmapped = apply_variables(collection.units, [variable], tmp_path)
    makers = _by_sample(collection.units, kept, "Manufacturer")
    assert makers["s0"] == "Siemens"
    assert makers["s1"] == "Acme"
    assert unmapped == []

    _write_map(tmp_path, "other", {"Siemens": ["SIEMENS"]})
    collapsed, unmapped = apply_variables(collection.units, [variable], tmp_path)
    makers = _by_sample(collection.units, collapsed, "Manufacturer")
    assert makers["s0"] == "Siemens"
    assert makers["s1"] == "Other"
    assert unmapped == []


def test_modality_filter_clears_other_rows_before_the_map(kvp_root: Path) -> None:
    collection = load_collection(kvp_root, "TinyKvp")
    variables = [
        Variable(
            source="KVP",
            as_="KVP",
            type="continuous",
            modalities=["CT"],
            nonnormal=True,
        ),
        Variable(
            source="Code",
            as_="Code",
            type="categorical",
            modalities=["CT"],
            map={"ok": "Yes"},
        ),
    ]
    out, unmapped = apply_variables(collection.units, variables, REPO)
    kvp = _by_id(collection.units, out, "SeriesInstanceUID", "KVP")
    code = _by_id(collection.units, out, "SeriesInstanceUID", "Code")

    assert kvp["se1"] == 120
    assert pd.isna(kvp["se2"])
    assert kvp["se3"] == 100
    assert pd.isna(kvp["se4"])
    assert code["se3"] == "Yes"
    assert pd.isna(code["se2"])
    assert unmapped == [Unmapped("Code", "X", 1)]


def test_optional_column_is_skipped_and_a_required_one_errors(kvp_root: Path) -> None:
    collection = load_collection(kvp_root, "TinyKvp")
    skipped = Variable(
        source="NotHere",
        as_="Skipped",
        type="categorical",
        optional=True,
    )
    out, unmapped = apply_variables(collection.units, [skipped], REPO)
    assert list(out.columns) == []
    assert unmapped == []

    required = Variable(source="NotHere", as_="Needed", type="categorical")
    with pytest.raises(ValueError, match="NotHere"):
        apply_variables(collection.units, [required], REPO)


def test_folding_keeps_thirty_levels_and_collapses_thirty_one(wide_root: Path) -> None:
    collection = load_collection(wide_root, "TinyWide")
    assert collection.units["Region"].nunique() == 31

    trimmed = collection.units.loc[collection.units["Region"] != "L30"].copy()
    _, folded = fold_levels(trimmed, ["Region"])
    assert folded == []

    variable = Variable(source="Region", as_="Region", type="categorical")
    out, _ = apply_variables(collection.units, [variable], REPO)
    folded_frame, folded = fold_levels(out, ["Region"])

    assert folded == [Folded("Region", 2)]
    levels = set(folded_frame["Region"].dropna())
    assert "L00" in levels
    assert "L28" in levels
    assert "L29" not in levels
    assert "L30" not in levels
    assert "Other (2 levels)" in levels


def _by_sample(
    units: pd.DataFrame, out: pd.DataFrame, column: str
) -> dict[str, object]:
    return _by_id(units, out, "SampleID", column)


def _by_id(
    units: pd.DataFrame, out: pd.DataFrame, key: str, column: str
) -> dict[str, object]:
    labelled = out.copy()
    labelled[key] = units[key].to_numpy()
    return {str(row[key]): row[column] for row in labelled.to_dict(orient="records")}


def _write_map(repo: Path, policy: str, values: dict[str, list[str]]) -> None:
    path = repo / "tableone" / "maps" / "vendor.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"description": "test map", "values": values, "unmapped": policy}
    path.write_text(yaml.safe_dump(payload, sort_keys=False), encoding="utf-8")
