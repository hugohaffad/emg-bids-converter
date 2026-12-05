"""Reader of the motor units saved by emg-studio (emg_studio.io.save_units, format version 1).

The file is a .npz archive holding a "metadata" entry, a JSON string:
{"format": "emg_studio.motor_units", "version": 1, "results": [...]}, with one result per decomposed
channel group (grid). In each result, "discharge_times" lists one {"__array__": <name>} per motor unit,
<name> being the archive entry that holds its discharges, in samples of the full signal (0 = first sample).
Only the discharges, group, sampling frequency and signal length of each result are read.
"""

import json
from pathlib import Path

import numpy as np

from ..models.derivatives.decomposition import Decomposition, MotorUnit

FORMAT = "emg_studio.motor_units"
FORMAT_VERSION = 1


def _samples(npz, value, where: str) -> tuple[int, ...]:
    """Return the sorted discharge samples stored in the archive entry a value points to"""
    if not (isinstance(value, dict) and list(value) == ["__array__"]):
        raise ValueError(f"{where}: expected an array of discharges, got {value!r}")
    array = npz[value["__array__"]]
    if not np.issubdtype(array.dtype, np.integer):
        raise ValueError(f"{where}: discharges must be integer sample indices, got dtype {array.dtype}")
    return tuple(sorted(int(sample) for sample in array.ravel()))


def read(path: Path) -> Decomposition:
    """Read the motor units of one recording saved by emg_studio.io.save_units"""
    path = Path(path)
    with np.load(path, allow_pickle=False) as npz:
        if "metadata" not in npz.files:
            raise ValueError(f"{path.name}: not a motor units file written by emg_studio.io.save_units")
        metadata = json.loads(str(npz["metadata"][()]))
        if metadata.get("format") != FORMAT:
            raise ValueError(f"{path.name}: not a motor units file written by emg_studio.io.save_units")
        if metadata.get("version") != FORMAT_VERSION:
            raise ValueError(f"{path.name}: format version {metadata.get('version')!r}; only version 1 is supported")

        results = metadata["results"]
        if not results:
            raise ValueError(f"{path.name}: no decomposition result")
        # Every result comes from the same recording: one sampling frequency and one signal length
        signals = {(float(r["sampling_frequency"]), int(r["n_samples"])) for r in results}
        if len(signals) > 1:
            raise ValueError(f"{path.name}: results with different (sampling_frequency, n_samples): {sorted(signals)}")
        (sampling_frequency, n_samples), = signals

        units = [
            MotorUnit(group=result["group"], discharges=_samples(npz, value, f"{path.name}, result {k}, unit {u}"))
            for k, result in enumerate(results)
            for u, value in enumerate(result["discharge_times"])
        ]
    return Decomposition(sampling_frequency=sampling_frequency, n_samples=n_samples, units=units)
