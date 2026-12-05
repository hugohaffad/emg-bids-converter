from collections.abc import Callable, Mapping, Sequence
from importlib.metadata import version
from pathlib import Path

from .batch.plan import PlannedRecording, check_plan
from .core.schema import load
from .models.dataset_description import DatasetDescription
from .models.emg.entities import Entities
from .models.ultrasound.entities import Entities as UltrasoundEntities
from .readers import emg_studio, read, ultrasound
from .writers.dataset import add_recording, init_dataset
from .writers.derivatives.dataset import init_derivative
from .writers.derivatives.decomposition import add_decomposition
from .writers.emg.naming import build_directory, build_filename
from .writers.ultrasound.image import add_image

PACKAGE = "emg-bids-converter"
CODE_URL = "https://github.com/hugohaffad/emg-bids-converter"


def create_dataset(root: Path, name: str, authors: list[str] | None = None,
                   license: str | None = None) -> list[Path]:
    """Create an empty BIDS dataset under root; return the written paths"""
    description = DatasetDescription(
        Name=name,
        BIDSVersion=load()["bids_version"],
        DatasetType="raw",
        Authors=authors,
        License=license,
        GeneratedBy=[{"Name": PACKAGE, "Version": version(PACKAGE), "CodeURL": CODE_URL}],
    )
    return init_dataset(root, description)


def create_derivative(root: Path, pipeline: str, pipeline_version: str | None = None,
                      pipeline_url: str | None = None, pipeline_description: str | None = None) -> list[Path]:
    """Create an empty derivative dataset in root/derivatives/<pipeline>; return the written paths.

    GeneratedBy lists the pipeline that produced the derivatives first (its Name gives the folder name),
    then this package, which only formats them.
    """
    pipeline_entry = {
        "Name": pipeline,
        "Version": pipeline_version,
        "CodeURL": pipeline_url,
        "Description": pipeline_description,
    }
    description = DatasetDescription(
        Name=pipeline,
        BIDSVersion=load()["bids_version"],
        DatasetType="derivative",
        GeneratedBy=[
            {key: value for key, value in pipeline_entry.items() if value is not None},
            {"Name": PACKAGE, "Version": version(PACKAGE), "CodeURL": CODE_URL},
        ],
        SourceDatasets=[{"URL": "../../"}],
    )
    return init_derivative(root, description)


def convert_recording(root: Path, file: Path, entities: Entities, emg_reference: str,
                      powerline_frequency: float = 50.0,
                      aux_descriptions: Mapping[str, str] | None = None,
                      task_description: str | None = None, emg_ground: str | None = None) -> list[Path]:
    """Read one recording file and add it to the dataset under root; return the written paths.

    aux_descriptions describes the auxiliary inputs by group, e.g. {"AUX1": "torque"}; task_description and
    emg_ground give the *_emg.json TaskDescription and EMGGround.
    """
    recording = read(
        file,
        task_name=entities.task,
        emg_reference=emg_reference,
        powerline_frequency=powerline_frequency,
        aux_descriptions=aux_descriptions,
        task_description=task_description,
        emg_ground=emg_ground,
    )
    return add_recording(root, entities, recording)


def convert_decomposition(root: Path, pipeline: str, file: Path, entities: Entities) -> list[Path]:
    """Read the motor units saved by emg-studio for one recording of the dataset under root, and add them
    to its derivative dataset of pipeline; return the written paths"""
    return add_decomposition(root, pipeline, entities, emg_studio.read(file))


def convert_ultrasound(root: Path, file: Path, entities: UltrasoundEntities) -> list[Path]:
    """Add one ultrasound image (DICOM, PNG or TIFF) to the dataset under root; return the written paths"""
    return add_image(root, entities, ultrasound.read(file))


def add_recordings(root: Path, plan: Sequence[PlannedRecording], emg_reference: str,
                   powerline_frequency: float = 50.0,
                   progress: Callable[[int, int, PlannedRecording], None] | None = None,
                   aux_descriptions: Mapping[str, str] | None = None,
                   emg_ground: str | None = None) -> list[Path]:
    """Convert every recording of the plan into the dataset under root; return the written paths.

    The whole plan is checked first (files, duplicates, recordings already in the dataset), so that
    a predictable problem stops the conversion before anything is written. progress, if given, is
    called before each recording with (index, total, recording).
    """
    root = Path(root)
    check_plan(plan)
    for item in plan:
        target = build_directory(root, item.entities) / build_filename(item.entities, "emg", ".bdf")
        if target.exists():
            raise FileExistsError(f"{target} already exists ({item.source.name})")

    written = []
    for index, item in enumerate(plan):
        if progress is not None:
            progress(index, len(plan), item)
        written += convert_recording(root, item.source, item.entities, emg_reference, powerline_frequency,
                                     aux_descriptions, emg_ground=emg_ground)
    return written
