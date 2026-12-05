from dataclasses import asdict, dataclass

from ...core import check_entity


@dataclass(frozen=True)
class Entities:
    """BIDS filename entities identifying one ultrasound image: sub-<label>[_ses-<label>][_acq-<label>]_us

    The schema has no filename rule for ultrasound, so the entities are those of the *_photo files of EMG,
    and each label is checked against the format of its entity.
    """
    subject: str
    session: str | None = None
    acquisition: str | None = None

    def __post_init__(self) -> None:
        for entity, value in asdict(self).items():
            if value is not None:
                check_entity(entity, value)
