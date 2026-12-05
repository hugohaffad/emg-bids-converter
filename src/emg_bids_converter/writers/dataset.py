"""Write the dataset-level files"""

from pathlib import Path
from typing import Any, Sequence

from ._json import write_json, write_mapping
from ._tsv import read_tsv, select_columns, write_tsv
from ..core.schema import load
from ..models.dataset import Dataset
from ..models.dataset_description import DatasetDescription
from ..models.emg.entities import Entities
from ..models.emg.recording import Recording
from ..models.participants import Participant
from .emg.naming import build_directory, build_filename
from .emg.recording import write_recording
from .readme import write_readme


def write_dataset_description_json(description: DatasetDescription, path: Path) -> None:
    """Write the dataset_description.json file"""
    write_json(description, path)


def write_participants_tsv(participants: Sequence[Participant], path: Path) -> None:
    """Write the participants.tsv file"""
    write_tsv(participants, path)


def _to_plain(value: Any) -> Any:
    """Convert schema Namespaces to plain dicts"""
    if hasattr(value, "items"):
        return {key: _to_plain(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_to_plain(item) for item in value]
    return value


def write_participants_json(participants: Sequence[Participant], path: Path) -> None:
    """Write participants.json"""
    columns = load().objects.columns
    data = {}
    for name in select_columns(participants):
        definition = columns[name].get("definition")
        if definition is not None:
            data[columns[name].name] = _to_plain(definition)
    write_mapping(data, path)


def participants_with(root: Path, subject: str) -> list[Participant]:
    """Read root/participants.tsv, if any, and add sub-<subject> to its rows when missing.

    rules.checks.dataset.ParticipantIDMismatch: every sub-<label> directory has a row in participants.tsv
    """
    path = Path(root) / "participants.tsv"
    participants = read_tsv(path, Participant) if path.is_file() else []
    participant_id = f"sub-{subject}"
    if participant_id not in {p.participant_id for p in participants}:
        participants.append(Participant(participant_id=participant_id))
    return participants


def write_participants(root: Path, participants: Sequence[Participant]) -> list[Path]:
    """Write root/participants.tsv and root/participants.json; return their paths"""
    tsv_path = Path(root) / "participants.tsv"
    json_path = Path(root) / "participants.json"
    write_participants_tsv(participants, tsv_path)
    write_participants_json(participants, json_path)
    return [tsv_path, json_path]


def write_dataset(root: Path, dataset: Dataset) -> list[Path]:
    """Write a whole dataset under root, which must not exist or be empty; return the written paths"""
    root = Path(root)
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(f"{root} is not empty")
    root.mkdir(parents=True, exist_ok=True)

    description_path = root / "dataset_description.json"
    participants_tsv_path = root / "participants.tsv"
    participants_json_path = root / "participants.json"

    write_dataset_description_json(dataset.description, description_path)
    write_participants_tsv(dataset.participants, participants_tsv_path)
    write_participants_json(dataset.participants, participants_json_path)
    written = [description_path, participants_tsv_path, participants_json_path]
    written.append(write_readme(root, dataset.description.Name))

    for entities, recording in dataset.recordings:
        written += write_recording(root, entities, recording)
    return written



def init_dataset(root: Path, description: DatasetDescription) -> list[Path]:
    """Create an empty dataset: dataset_description.json and README.md under root, which must not exist or be empty"""
    root = Path(root)
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(f"{root} is not empty")
    root.mkdir(parents=True, exist_ok=True)

    description_path = root / "dataset_description.json"
    write_dataset_description_json(description, description_path)
    return [description_path, write_readme(root, description.Name)]


def add_recording(root: Path, entities: Entities, recording: Recording) -> list[Path]:
    """Add one recording to a dataset created by init_dataset, and its subject to participants.tsv"""
    root = Path(root)
    if not (root / "dataset_description.json").is_file():
        raise FileNotFoundError(f"{root} has no dataset_description.json: create the dataset with init first")
    signal_path = build_directory(root, entities) / build_filename(entities, "emg", ".bdf")
    if signal_path.exists():
        raise FileExistsError(f"{signal_path} already exists")

    # Read participants.tsv before writing anything, so that a bad file leaves the dataset untouched
    participants = participants_with(root, entities.subject)
    written = write_recording(root, entities, recording)
    return written + write_participants(root, participants)
