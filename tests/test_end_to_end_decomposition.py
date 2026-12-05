"""End-to-end: recording in a dataset + emg-studio motor units file -> derivative dataset -> bids-validator.

Runs without data files: the recording is synthetic, and the motor units file is written in the format of
emg_studio.io.save_units (version 1). The bids-validator step needs the `bids-validator` executable on the
PATH; otherwise it is skipped.
"""

import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from emg_bids_converter.api import convert_decomposition, create_dataset, create_derivative
from emg_bids_converter.models.emg.channels import Channel
from emg_bids_converter.models.emg.entities import Entities
from emg_bids_converter.models.emg.recording import Recording
from emg_bids_converter.models.emg.sidecars import Sidecar
from emg_bids_converter.writers.dataset import add_recording

FS = 2048.0
N_SAMPLES = 4096
PIPELINE = "motor-unit-decomposition"
ENTITIES = Entities(subject="01", task="mvc", run="1")


def _recording(task: str = "mvc") -> Recording:
    """Two channels, each in its own group (grid)"""
    channels = [Channel(name__channels=str(i), type__channels="EMG", units="mV", group__emg=f"IN{i}") for i in (1, 2)]
    metadata = Sidecar(
        EMGPlacementScheme="Other", EMGPlacementSchemeDescription="Synthetic test recording",
        EMGReference="Not specified (end-to-end test)", SamplingFrequency=FS, PowerLineFrequency=50.0,
        RecordingType="continuous", SoftwareFilters="n/a", TaskName=task, EMGChannelCount=2,
    )
    signal = np.random.default_rng(0).standard_normal((2, N_SAMPLES))
    return Recording(signal=signal, channels=channels, electrodes=[], coordinate_systems={}, metadata=metadata)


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


def _bids_validator(root: Path) -> None:
    """Run bids-validator on root and fail the test on any error; skip if it is not installed"""
    executable = shutil.which("bids-validator")
    if executable is None:
        pytest.skip("bids-validator is not installed")
    result = subprocess.run([executable, str(root)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_decomposition_is_added_to_the_derivative_dataset(tmp_path):
    root = tmp_path / "ds"
    create_dataset(root, "Decomposition end-to-end test")
    add_recording(root, ENTITIES, _recording())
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
    add_recording(root, rest, _recording("rest"))
    empty = _save_units(tmp_path / "empty.npz", [("IN1", []), ("IN2", [[]])])
    tsv, sidecar = convert_decomposition(root, PIPELINE, empty, rest)
    assert tsv.read_text(encoding="utf-8") == "onset\tduration\tsample\tunit_id\tevent_type\n"
    assert set(json.loads(sidecar.read_text(encoding="utf-8"))) == {"sample", "unit_id", "event_type"}

    # The raw dataset stays valid: bids-validator does not descend into derivatives/ by default
    _bids_validator(root)
