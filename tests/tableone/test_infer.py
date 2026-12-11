"""Draft configs, including the path that does not import jarvais."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

from imgindex.parquet import csv_to_parquet
from imgindex.tableone.cli import main
from imgindex.tableone.config import Variable, dump_config, load_config
from imgindex.tableone.infer import draft_config
from imgindex.tableone.load import Collection, load_collection


@pytest.fixture
def fallback(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("imgindex.tableone.infer._import_infer_types", lambda: None)


def test_draft_excludes_index_columns_and_hints(
    nifti_root: Path, fallback: None
) -> None:
    collection = load_collection(nifti_root, "TinyNifti")
    config = draft_config(collection)

    assert config.collection == "TinyNifti"
    assert config.unit == "image"
    assert config.groupby is None
    assert config.exclude["SampleID"] == "index"
    assert config.exclude["file_type"] == "index"
    assert config.exclude["PatientID"] == "index"
    assert config.exclude["filepath"] == "index"
    assert config.exclude["folder"] == "index"
    assert config.exclude["instances"] == "index"
    assert config.exclude["Licence"] == "index"
    assert config.exclude["Manufacturer"] == "constant"
    assert config.exclude["Note"] == "free_text"
    assert config.exclude["StudyDate"] == "date"
    assert config.exclude["Acquired"] == "date"
    assert config.exclude["Accession"] == "identifier"

    by_source = {variable.source: variable for variable in config.variables}
    assert set(by_source) == {"PatientAge", "PatientSex", "Weight", "Modality"}
    assert by_source["PatientAge"].type == "continuous"
    assert by_source["PatientAge"].parse == "dicom_age"
    assert by_source["PatientSex"].type == "categorical"
    assert by_source["PatientSex"].parse is None
    assert by_source["Weight"].type == "continuous"
    assert by_source["Weight"].parse is None
    assert all(variable.map is None for variable in config.variables)
    assert [variable.level for variable in config.variables] == ["unit"] * len(
        config.variables
    )
    assert [variable.source for variable in config.variables] == [
        column for column in collection.units.columns if column not in config.exclude
    ]


def test_dicom_draft_keeps_derived_objects_out_of_variables(
    dicom_root: Path, fallback: None
) -> None:
    collection = load_collection(dicom_root, "TinyDicom")
    config = draft_config(collection)

    assert config.unit == "series"
    assert config.exclude["SeriesInstanceUID"] == "index"
    assert config.exclude["StudyInstanceUID"] == "index"
    assert config.exclude["FrameOfReferenceUID"] == "index"
    assert config.exclude["DoseUID"] == "index"
    assert config.exclude["Category"] == "index"
    assert config.exclude["PatientID"] == "index"
    assert "SEG" not in set(collection.units["Modality"])

    by_source = {variable.source: variable for variable in config.variables}
    assert by_source["PatientSex"].type == "categorical"
    assert by_source["PatientAge"].parse == "dicom_age"
    assert by_source["PatientWeight"].type == "continuous"
    assert by_source["Modality"].type == "categorical"


def test_fallback_skips_high_cardinality_strings(fallback: None) -> None:
    frame = pd.DataFrame(
        {
            "NoteCode": [f"c{index % 25}" for index in range(40)],
            "Weight": list(range(40)),
            "Contrast": [index % 2 == 0 for index in range(40)],
        }
    )
    collection = Collection(
        name="X",
        kind="nifti",
        patients=None,
        units=frame,
        unit_name="image",
        counts={"images": len(frame)},
    )
    config = draft_config(collection)
    sources = {variable.source for variable in config.variables}

    assert "NoteCode" not in sources
    assert config.exclude["NoteCode"] == "unclassified"
    assert sources == {"Weight", "Contrast"}
    kinds = {variable.source: variable.type for variable in config.variables}
    assert kinds == {"Weight": "continuous", "Contrast": "categorical"}


def test_config_roundtrip_dumps_alias_and_keeps_order(
    nifti_root: Path, tmp_path: Path, fallback: None
) -> None:
    config = draft_config(load_collection(nifti_root, "TinyNifti"))
    config.variables[0] = config.variables[0].model_copy(update={"as_": "renamed"})
    path = dump_config(config, tmp_path / "draft.yaml")
    text = path.read_text(encoding="utf-8")

    assert "as: renamed" in text
    assert "as_:" not in text
    assert "map:" not in text
    assert "parse: dicom_age" in text
    assert text.splitlines()[0] == "collection: TinyNifti"

    loaded = load_config(path)
    assert loaded.variables[0].as_ == "renamed"
    assert loaded.variables[0].source == config.variables[0].source
    assert list(loaded.exclude) == list(config.exclude)
    assert loaded.exclude == config.exclude


def test_unknown_parse_is_rejected() -> None:
    with pytest.raises(ValidationError):
        Variable(source="PatientAge", as_="age", type="continuous", parse="years")


def test_draft_with_jarvais(nifti_root: Path) -> None:
    pytest.importorskip("jarvais")
    config = draft_config(load_collection(nifti_root, "TinyNifti"))

    assert config.collection == "TinyNifti"
    assert config.exclude["SampleID"] == "index"
    assert all(variable.map is None for variable in config.variables)


def test_profile_command_writes_profile_and_draft(
    nifti_root: Path, tmp_path: Path, fallback: None
) -> None:
    out = tmp_path / "build"
    code = main(["profile", "TinyNifti", "--root", str(nifti_root), "--out", str(out)])

    assert code == 0
    profile = out / "TinyNifti" / "tableone" / "profile.json"
    draft = out / "TinyNifti" / "tableone" / "draft.yaml"
    assert profile.is_file()
    assert draft.is_file()
    assert load_config(draft).collection == "TinyNifti"


def test_profile_all_continues_after_a_bad_collection(
    tmp_path: Path, fallback: None
) -> None:
    root = tmp_path / "root"
    csv_to_parquet(
        pd.DataFrame(
            {
                "SampleID": ["s1", "s2"],
                "file_type": ["image", "image"],
                "Modality": ["CT", "MR"],
                "PatientSex": ["M", "F"],
            }
        ),
        root / "TinyNifti" / "parquet",
    )
    broken = root / "Broken" / "parquet" / "Modality=CT"
    broken.mkdir(parents=True)
    (broken / "part-0.parquet").write_text("not parquet", encoding="utf-8")
    (root / ".imgnet_index_revision.json").write_text("{}", encoding="utf-8")
    (root / "notes.txt").write_text("skip me", encoding="utf-8")
    (root / "SkipMe").mkdir()

    code = main(
        ["profile", "--all", "--root", str(root), "--out", str(tmp_path / "out")]
    )

    assert code == 1
    assert (tmp_path / "out" / "TinyNifti" / "tableone" / "draft.yaml").is_file()
    assert not (tmp_path / "out" / "Broken" / "tableone" / "draft.yaml").exists()


def test_published_flag_uses_published_root(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    seen: dict[str, object] = {}

    def fake(explicit: object) -> None:
        seen["explicit"] = explicit

    monkeypatch.setattr("imgindex.tableone.cli.published_root", fake)
    code = main(["profile", "AMOS", "--published"])

    assert code == 1
    assert seen["explicit"] is None
    assert "published index not found" in capsys.readouterr().err


def test_every_column_is_a_variable_or_excluded() -> None:
    frame = pd.DataFrame(
        {
            "StudyTime": [101010.0, 121212.0, 131313.0],
            "EchoTime": [2.1, 3.4, 4.5],
            "Position": [[1, 2, 3], [4, 5, 6], [7, 8, 9]],
        }
    )
    collection = Collection(
        name="X",
        kind="dicom",
        patients=None,
        units=frame,
        unit_name="series",
        counts={},
    )
    cfg = draft_config(collection)
    chosen = {variable.source for variable in cfg.variables}

    assert cfg.exclude["StudyTime"] == "time of day"
    assert "EchoTime" in chosen
    assert chosen | set(cfg.exclude) == set(frame.columns)
