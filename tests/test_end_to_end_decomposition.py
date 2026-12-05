"""End-to-end: recording in a dataset + emg-studio motor units file -> derivative dataset -> bids-validator.

Runs without data files: the recording is synthetic (conftest.py), and the motor units file is written in the
format of emg_studio.io.save_units (version 1).
"""

import json
from pathlib import Path

import numpy as np
import pytest

from emg_bids_converter.api import convert_decomposition, create_dataset, create_derivative
from emg_bids_converter.models.emg.entities import Entities
from emg_bids_converter.writers.dataset import add_recording

FS = 2048.0
N_SAMPLES = 4096
PIPELINE = "motor-unit-decomposition"
ENTITIES = Entities(subject="01", task="mvc", run="1")


def _save_units(path: Path, results: list[tuple[str, list[list[int]]]], fs: float = FS) -> Path:
    """Write (group, discharges of each unit) results as emg_studio.io.save_units does (format version 1)"""
    arrays, records = {}, []
    for k, (group, units) in enumerate(results):
        references = []
        for discharges in units:
            name = f"r{k}_{len(arrays)}"
            arrays[name] = np.asarray(discharges, dtype=np.int32)
            references.append({"__array__": name})
        records.append({"method": "muedit", "group": group, "sampling_frequency": fs, "n_samples": N_SAMPLES,
                        "windows": [[0, N_SAMPLES - 1]], "discharge_times": references})
    metadata = {"format": "emg_studio.motor_units", "version": 1, "results": records}
    np.savez(path, metadata=np.array(json.dumps(metadata)), **arrays)
    return path


def test_decomposition_is_added_to_the_derivative_dataset(tmp_path, synthetic_recording, bids_validator):
    root = tmp_path / "ds"
    create_dataset(root, "Decomposition end-to-end test")
    add_recording(root, ENTITIES, synthetic_recording(sampling_frequency=FS, n_samples=N_SAMPLES))
    create_derivative(root, PIPELINE)

    # IN1: units 0 and 1; IN2: unit 2. emg-studio numbers units within each group, the events.tsv across them
    units = _save_units(tmp_path / "units.npz", [("IN1", [[100, 2000], [150]]), ("IN2", [[120, 4095]])])
    tsv, sidecar = convert_decomposition(root, PIPELINE, units, ENTITIES)

    stem = "sub-01_task-mvc_run-1_desc-decomposition_events"
    assert tsv == root / "derivatives" / PIPELINE / "sub-01" / "emg" / f"{stem}.tsv"
    assert sidecar == tsv.with_suffix(".json")
    lines = [line.split("\t") for line in tsv.read_text(encoding="utf-8").splitlines()]
    assert lines[0] == ["onset", "duration", "sample", "unit_id", "event_type", "group"]
    assert [(row[2], row[3], row[5]) for row in lines[1:]] == [
        ("100", "0", "IN1"), ("120", "2", "IN2"), ("150", "1", "IN1"), ("2000", "0", "IN1"), ("4095", "2", "IN2"),
    ]
    assert all(float(row[0]) == int(row[2]) / FS for row in lines[1:])
    assert set(json.loads(sidecar.read_text(encoding="utf-8"))) == {"sample", "unit_id", "event_type", "group"}

    # Refused before anything is written
    with pytest.raises(FileExistsError):
        convert_decomposition(root, PIPELINE, units, ENTITIES)
    with pytest.raises(ValueError, match="2000.0 Hz"):
        convert_decomposition(root, PIPELINE, _save_units(tmp_path / "fs.npz", [("IN1", [[1]])], fs=2000.0),
                              Entities(subject="01", task="mvc", run="1"))
    with pytest.raises(ValueError, match="IN9"):
        convert_decomposition(root, PIPELINE, _save_units(tmp_path / "g.npz", [("IN9", [[1]])]), ENTITIES)
    with pytest.raises(FileNotFoundError, match="add the recording"):
        convert_decomposition(root, PIPELINE, units, Entities(subject="01", task="rest"))

    # No motor unit found: the table has its header only (MUnitQuest's columns), and is still described
    rest = Entities(subject="01", task="rest")
    add_recording(root, rest, synthetic_recording("rest", FS, N_SAMPLES))
    empty = _save_units(tmp_path / "empty.npz", [("IN1", []), ("IN2", [[]])])
    tsv, sidecar = convert_decomposition(root, PIPELINE, empty, rest)
    assert tsv.read_text(encoding="utf-8") == "onset\tduration\tsample\tunit_id\tevent_type\n"
    assert set(json.loads(sidecar.read_text(encoding="utf-8"))) == {"sample", "unit_id", "event_type"}

    # The raw dataset stays valid: bids-validator does not descend into derivatives/ by default
    bids_validator(root)


def test_cli_init_derivative_then_add_decomposition(tmp_path, synthetic_recording, bids_validator, capsys):
    """emg-bids init-derivative, then emg-bids add-decomposition, on a dataset holding the recording"""
    from emg_bids_converter.cli import main

    root = tmp_path / "ds"
    create_dataset(root, "Decomposition CLI test")
    add_recording(root, ENTITIES, synthetic_recording(sampling_frequency=FS, n_samples=N_SAMPLES))
    units = _save_units(tmp_path / "units.npz", [("IN1", [[100, 2000]]), ("IN2", [[120]])])

    assert main(["init-derivative", str(root), "--pipeline-version", "0.2.0"]) == 0
    description = json.loads((root / "derivatives" / PIPELINE / "dataset_description.json").read_text(encoding="utf-8"))
    assert description["GeneratedBy"][0] == {"Name": PIPELINE, "Version": "0.2.0"}
    assert main(["add-decomposition", str(root), str(units), "--subject", "01", "--task", "mvc", "--run", "1"]) == 0
    assert (root / "derivatives" / PIPELINE / "sub-01/emg/sub-01_task-mvc_run-1_desc-decomposition_events.tsv").is_file()
    # a second time is refused with a message, not a traceback
    assert main(["add-decomposition", str(root), str(units), "--subject", "01", "--task", "mvc", "--run", "1"]) == 1
    assert "already exists" in capsys.readouterr().err
    bids_validator(root)
