"""Motor unit decomposition of one EMG recording.

Written as MUnitQuest does: one row per discharge in
derivatives/<pipeline>/sub-<label>/[ses-<label>/]emg/<source-entities>_desc-decomposition_events.tsv
"""

from dataclasses import asdict, dataclass

from ...core import check_row

_CONTEXT = {"datatype": "emg", "suffix": "events", "extension": ".tsv"}

# event_type of every row, as in MUnitQuest
DISCHARGE = "motor-unit-spike"


@dataclass(frozen=True)
class Discharge:
    """Class implementing the fields of the *_desc-decomposition_events.tsv file (one row: one discharge)"""
    onset: float
    duration: float
    sample: int
    unit_id: int
    event_type: str
    group: str | None = None

    def __post_init__(self) -> None:
        check_row(asdict(self), _CONTEXT)
        # sample and unit_id are additional columns: the schema gives them no definition to check against
        for name in ("sample", "unit_id"):
            value = getattr(self, name)
            if type(value) is not int or value < 0:
                raise ValueError(f"invalid {name}={value!r}: must be a non-negative integer")


@dataclass(frozen=True)
class MotorUnit:
    """The discharges of one motor unit, in samples of the decomposed signal (0 = first sample)"""
    group: str | None
    discharges: tuple[int, ...]

    def __post_init__(self) -> None:
        if any(type(sample) is not int for sample in self.discharges):
            raise TypeError("discharges must be Python integers (sample indices)")
        if any(a >= b for a, b in zip(self.discharges, self.discharges[1:])):
            raise ValueError("discharges must be strictly increasing (sorted, without duplicates)")


@dataclass(frozen=True, eq=False, repr=False)
class Decomposition:
    """The motor units identified in one recording, whatever the software that decomposed it."""
    sampling_frequency: float
    n_samples: int
    units: list[MotorUnit]

    def __post_init__(self) -> None:
        if not self.sampling_frequency > 0:
            raise ValueError(f"sampling_frequency must be positive, got {self.sampling_frequency!r}")
        for unit_id, unit in enumerate(self.units):
            outside = [s for s in unit.discharges if not 0 <= s < self.n_samples]
            if outside:
                raise ValueError(
                    f"unit {unit_id} has discharges outside the signal (samples 0 to {self.n_samples - 1}): "
                    f"{outside[:5]}"
                )

    def discharges(self) -> list[Discharge]:
        """Return the rows of *_desc-decomposition_events.tsv, sorted by onset.

        unit_id numbers the units of the whole recording (0 to n-1, in the order of self.units), so that it
        stays unique when several groups (grids) were decomposed; group tells which one a unit comes from.
        """
        rows = [
            Discharge(
                onset=sample / self.sampling_frequency,
                duration=0.0,
                sample=sample,
                unit_id=unit_id,
                event_type=DISCHARGE,
                group=unit.group,
            )
            for unit_id, unit in enumerate(self.units)
            for sample in unit.discharges
        ]
        return sorted(rows, key=lambda row: (row.sample, row.unit_id))
