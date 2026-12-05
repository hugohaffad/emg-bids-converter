"""Shared helpers of the end-to-end tests that need no data file: a synthetic recording and bids-validator."""

import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from emg_bids_converter.models.emg.channels import Channel
from emg_bids_converter.models.emg.recording import Recording
from emg_bids_converter.models.emg.sidecars import Sidecar


@pytest.fixture
def synthetic_recording():
    """Return a function building a synthetic recording with one EMG channel per group and, if aux_frequency
    is given, an auxiliary channel (torque, in V) sampled at that frequency"""
    def build(task: str = "mvc", sampling_frequency: float = 2048.0, n_samples: int = 4096,
              groups: tuple[str, ...] = ("IN1", "IN2"), aux_frequency: float | None = None) -> Recording:
        rng = np.random.default_rng(0)
        channels = [Channel(name__channels=str(i), type__channels="EMG", units="mV", group__emg=group)
                    for i, group in enumerate(groups, start=1)]
        signals = [rng.standard_normal(n_samples) for _ in groups]
        if aux_frequency is not None:
            channels.append(Channel(name__channels=str(len(groups) + 1), type__channels="MISC", units="V",
                                    description="torque", sampling_frequency=aux_frequency, group__emg="AUX1"))
            signals.append(rng.uniform(0, 2.5, round(n_samples / sampling_frequency * aux_frequency)))
        metadata = Sidecar(
            EMGPlacementScheme="Other", EMGPlacementSchemeDescription="Synthetic test recording",
            EMGReference="Not specified (end-to-end test)", SamplingFrequency=sampling_frequency,
            PowerLineFrequency=50.0, RecordingType="continuous", SoftwareFilters="n/a", TaskName=task,
            EMGChannelCount=len(groups),
        )
        return Recording(signals=signals, channels=channels, electrodes=[], coordinate_systems={}, metadata=metadata)
    return build


@pytest.fixture
def bids_validator():
    """Return a function running bids-validator on a dataset and failing the test on any error.

    Needs the `bids-validator` executable on the PATH (deno install -ERWN -g -n bids-validator jsr:@bids/validator);
    otherwise the test is skipped when the function is called.
    """
    def run(root: Path) -> None:
        executable = shutil.which("bids-validator")
        if executable is None:
            pytest.skip("bids-validator is not installed")
        result = subprocess.run([executable, str(root)], capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
    return run
