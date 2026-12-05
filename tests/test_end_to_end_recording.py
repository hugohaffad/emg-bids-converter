"""End-to-end: a synthetic recording mixing sampling frequencies (EMG at 2048 Hz, torque at 512 Hz) ->
dataset -> BDF and channels.tsv read back -> bids-validator. Runs without data files."""

import numpy as np
import pytest
from pyedflib import highlevel

from emg_bids_converter.api import create_dataset
from emg_bids_converter.models.emg.channels import Channel
from emg_bids_converter.models.emg.entities import Entities
from emg_bids_converter.models.emg.recording import Recording
from emg_bids_converter.writers._tsv import read_tsv
from emg_bids_converter.writers.dataset import add_recording


def test_channels_keep_their_own_sampling_frequency(tmp_path, synthetic_recording, bids_validator):
    recording = synthetic_recording(sampling_frequency=2048.0, n_samples=4096, aux_frequency=512.0)
    root = tmp_path / "ds"
    create_dataset(root, "Mixed sampling frequencies")
    add_recording(root, Entities(subject="01", task="mvc"), recording)

    signals, headers, _ = highlevel.read_edf(str(root / "sub-01/emg/sub-01_task-mvc_emg.bdf"))
    assert [(h["label"], h["sample_frequency"], h["dimension"]) for h in headers] == [
        ("1", 2048.0, "mV"), ("2", 2048.0, "mV"), ("3", 512.0, "V"),
    ]
    assert [len(signal) for signal in signals] == [4096, 4096, 1024]
    np.testing.assert_allclose(signals[2], recording.signals[2], rtol=0, atol=3 / 2**22)

    torque = read_tsv(root / "sub-01/emg/sub-01_task-mvc_channels.tsv", Channel)[2]
    assert (torque.type__channels, torque.units, torque.sampling_frequency, torque.group__emg, torque.description) \
        == ("MISC", "V", 512.0, "AUX1", "torque")
    bids_validator(root)


def test_channels_must_cover_the_same_duration(synthetic_recording):
    recording = synthetic_recording(sampling_frequency=2048.0, n_samples=4096, aux_frequency=512.0)
    signals = [*recording.signals[:2], recording.signals[2][:-2]]  # torque 2 samples (4 ms) too short
    with pytest.raises(ValueError, match="the recording lasts 2.0 s"):
        Recording(signals=signals, channels=recording.channels, electrodes=[], coordinate_systems={},
                  metadata=recording.metadata)
