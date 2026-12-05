from dataclasses import dataclass
import numpy as np

from .channels import Channel
from .electrodes import Electrode
from .coordinate_systems import CoordinateSystem
from .sidecars import Sidecar


@dataclass(frozen=True, eq=False, repr=False)
class Recording:
    """One EMG recording: its signals and every file describing it.

    signals holds one 1-D array per channel, in the order of channels.tsv, so that each channel keeps its
    own sampling frequency: its channels.tsv sampling_frequency, or else the SamplingFrequency of *_emg.json
    (e.g. a torque recorded at 500 Hz next to EMG at 2000 Hz). All channels cover the same duration.
    """
    signals: list[np.ndarray]
    channels: list[Channel]
    electrodes: list[Electrode]
    coordinate_systems: dict[str, CoordinateSystem]
    metadata: Sidecar

    def sampling_frequency(self, index: int) -> float:
        """Return the sampling frequency of the channel at index, in Hz"""
        channel_frequency = self.channels[index].sampling_frequency
        return channel_frequency if channel_frequency is not None else self.metadata.SamplingFrequency

    def __post_init__(self) -> None:
        if len(self.signals) != len(self.channels):
            raise ValueError(f"{len(self.signals)} signals for {len(self.channels)} channels")
        for index, signal in enumerate(self.signals):
            if signal.ndim != 1:
                raise ValueError(f"signal of channel {self.channels[index].name__channels!r} must be 1-D, "
                                 f"got {signal.ndim}-D")
        # Every channel covers the duration of the first one, to within one of its own samples
        duration = len(self.signals[0]) / self.sampling_frequency(0) if self.signals else 0.0
        for index, signal in enumerate(self.signals):
            expected = duration * self.sampling_frequency(index)
            if abs(len(signal) - expected) >= 1:
                raise ValueError(
                    f"channel {self.channels[index].name__channels!r} has {len(signal)} samples at "
                    f"{self.sampling_frequency(index)} Hz, the recording lasts {duration} s"
                )

        # rules.tabular_data.emg.EMGChannels: index_columns [name]
        seen_channels = set()
        for c in self.channels:
            if c.name__channels in seen_channels:
                raise ValueError(f"duplicate channel name {c.name__channels!r}")
            seen_channels.add(c.name__channels)

        # rules.tabular_data.emg.EMGElectrodes: index_columns [name, group]
        seen_electrodes = set()
        for e in self.electrodes:
            key = (e.name__electrodes, e.group__emg)
            if key in seen_electrodes:
                raise ValueError(f"duplicate electrode (name, group)={key!r}")
            seen_electrodes.add(key)

        # rules.checks.emg.EMGChannelCountReq: EMGChannelCount must equal the number of channels with type "EMG"
        if self.metadata.EMGChannelCount is not None:
            emg_count = sum(1 for c in self.channels if c.type__channels == "EMG")
            if self.metadata.EMGChannelCount != emg_count:
                raise ValueError(
                    f"EMGChannelCount={self.metadata.EMGChannelCount} does not match "
                    f"{emg_count} channels of type EMG"
                )

        # objects.columns.reference__emg: "bipolar" or the name of an electrode in electrodes.tsv
        electrode_names = {e.name__electrodes for e in self.electrodes}
        for c in self.channels:
            ref = c.reference__emg
            if ref is not None and ref != "bipolar" and ref not in electrode_names:
                raise ValueError(
                    f"channel {c.name__channels!r} reference={ref!r} "
                    f"is neither 'bipolar' nor a known electrode name"
                )

        # rules.checks.emg.EMGCoordSysMatch: electrodes.tsv coordinate_system must be a declared space label
        declared_spaces = set(self.coordinate_systems)
        for e in self.electrodes:
            if e.coordinate_system is not None and e.coordinate_system not in declared_spaces:
                raise ValueError(
                    f"electrode {e.name__electrodes!r} coordinate_system={e.coordinate_system!r} "
                    f"is not among declared coordinate systems {sorted(declared_spaces)}"
                )

        # rules.checks.emg.EMGCoordSysParents: ParentCoordinateSystem must be a declared space label
        for space, cs in self.coordinate_systems.items():
            if cs.ParentCoordinateSystem is not None and cs.ParentCoordinateSystem not in declared_spaces:
                raise ValueError(
                    f"coordinate system {space!r} has ParentCoordinateSystem={cs.ParentCoordinateSystem!r}, "
                    f"which is not among declared coordinate systems {sorted(declared_spaces)}"
                )
