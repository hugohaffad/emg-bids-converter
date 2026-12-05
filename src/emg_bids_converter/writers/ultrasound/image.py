"""Write ultrasound images into a dataset, as unspecified raw data kept in their own format"""

from pathlib import Path

from ...models.ultrasound.entities import Entities
from ...models.ultrasound.image import Image
from ..bidsignore import add_to_bidsignore
from ..dataset import participants_with, write_participants
from .naming import DATATYPE, build_directory, build_filename

# Ultrasound is not a BIDS datatype: bids-validator skips its directories (gitignore-style pattern). No trailing
# slash: the validator tests a directory by its path without one ("sub-01/us"), which "us/" would not match
IGNORED = f"sub-*/**/{DATATYPE}"


def add_image(root: Path, entities: Entities, image: Image) -> list[Path]:
    """Add one ultrasound image to a dataset created by init_dataset, and its subject to participants.tsv"""
    root = Path(root)
    if not (root / "dataset_description.json").is_file():
        raise FileNotFoundError(f"{root} has no dataset_description.json: create the dataset with init first")
    directory = build_directory(root, entities)
    # One image per set of entities, whatever its format
    existing = sorted(directory.glob(build_filename(entities, ".*"))) if directory.is_dir() else []
    if existing:
        raise FileExistsError(f"{existing[0]} already exists")

    # Read participants.tsv before writing anything, so that a bad file leaves the dataset untouched
    participants = participants_with(root, entities.subject)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / build_filename(entities, image.extension)
    path.write_bytes(image.data)
    return [path, add_to_bidsignore(root, IGNORED), *write_participants(root, participants)]
