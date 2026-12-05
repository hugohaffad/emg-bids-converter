"""Serialize a Recording's signal to a BDF+ file"""

from pathlib import Path

import numpy as np
import pyedflib
from pyedflib import highlevel

from ...models.emg.recording import Recording


def _physical_bound(signal: np.ndarray) -> float:
    """Symmetric physical range of one channel, rounded up; 1.0 for an all-zero or empty channel"""
    bound = float(np.ceil(np.abs(signal).max())) if signal.size else 0.0
    return bound if bound > 0 else 1.0


def write_bdf(recording: Recording, path: Path) -> None:
    """Write the recording's signals to a BDF+ file, each channel at its own sampling frequency"""
    signals = [np.ascontiguousarray(signal, dtype=np.float64) for signal in recording.signals]
    headers = []
    for index, (channel, signal) in enumerate(zip(recording.channels, signals)):
        bound = _physical_bound(signal)
        headers.append(
            highlevel.make_signal_header(
                label = channel.name__channels,
                dimension = channel.units,
                sample_frequency = recording.sampling_frequency(index),
                physical_min = -bound,
                physical_max = bound,
                digital_min = -(2 ** 23),
                digital_max = 2 ** 23 - 1,
            )
        )
    highlevel.write_edf(str(path), signals, headers, file_type=pyedflib.FILETYPE_BDFPLUS)