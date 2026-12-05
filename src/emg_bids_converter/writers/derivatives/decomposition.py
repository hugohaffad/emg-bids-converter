"""Write the motor unit decomposition of one recording into a derivative dataset"""

import json
import math
from pathlib import Path

from .._json import write_mapping
from .._tsv import read_tsv, select_columns, write_tsv
from ...models.derivatives.decomposition import DISCHARGE, Decomposition, Discharge
from ...models.emg.channels import Channel
from ...models.emg.entities import Entities
from ..emg.naming import build_directory, build_filename
from .dataset import derivative_root
from .naming import build_derivative_filename

DESC = "decomposition"

# The columns the schema does not define, described in the JSON sidecar as BIDS asks for additional columns
_COLUMNS = {
    "sample": {"Description": "Index of the discharge in the samples of the recording (0 = first sample)"},
    "unit_id": {"Description": "Identifier of the motor unit, unique within the recording"},
    "event_type": {"Description": "Category of the event", "Levels": {DISCHARGE: "Motor unit discharge"}},
    "group": {
        "Description": "Channel group (electrode grid) the motor unit was identified in, "
                       "as named in the group column of the recording's channels.tsv",
    },
}


def write_decomposition_events(decomposition: Decomposition, tsv_path: Path, json_path: Path) -> None:
    """Write *_desc-decomposition_events.tsv and its JSON sidecar.

    A decomposition without any discharge (no motor unit found) gives a table with its header only, which
    tells "decomposed, nothing found" from "not decomposed", as MUnitQuest does.
    """
    rows = decomposition.discharges()
    write_tsv(rows, tsv_path, cls=Discharge)
    columns = select_columns(rows, cls=Discharge)
    write_mapping({column: _COLUMNS[column] for column in columns if column in _COLUMNS}, json_path)


def add_decomposition(root: Path, pipeline: str, entities: Entities, decomposition: Decomposition) -> list[Path]:
    """Add the decomposition of one recording of the dataset under root to its derivative dataset of pipeline.

    The derivative dataset must have been created by init_derivative, and the recording added to the
    dataset: the decomposition must have its sampling frequency, and its groups must be among the groups
    of its channels.tsv. Return the written paths.
    """
    root = Path(root)
    pipeline_root = derivative_root(root, pipeline)
    if not (pipeline_root / "dataset_description.json").is_file():
        raise FileNotFoundError(f"{pipeline_root} has no dataset_description.json: create the derivative dataset first")

    # The source recording, as written by add_recording
    source_directory = build_directory(root, entities)
    source = source_directory / build_filename(entities, "emg", ".bdf")
    if not source.is_file():
        raise FileNotFoundError(f"{source} does not exist: add the recording to the dataset first")
    sidecar = json.loads((source_directory / build_filename(entities, "emg", ".json")).read_text(encoding="utf-8"))
    if not math.isclose(decomposition.sampling_frequency, sidecar["SamplingFrequency"]):
        raise ValueError(
            f"the decomposition was made at {decomposition.sampling_frequency} Hz, "
            f"{source.name} is sampled at {sidecar['SamplingFrequency']} Hz"
        )
    channels = read_tsv(source_directory / build_filename(entities, "channels", ".tsv"), Channel)
    groups = {channel.group__emg for channel in channels}
    unknown = sorted({str(unit.group) for unit in decomposition.units if unit.group not in groups})
    if unknown:
        raise ValueError(f"group(s) {unknown} are not in the channels.tsv of {source.name}")

    directory = build_directory(pipeline_root, entities)
    tsv_path = directory / build_derivative_filename(entities, DESC, "events", ".tsv")
    json_path = directory / build_derivative_filename(entities, DESC, "events", ".json")
    if tsv_path.exists():
        raise FileExistsError(f"{tsv_path} already exists")
    directory.mkdir(parents=True, exist_ok=True)
    write_decomposition_events(decomposition, tsv_path, json_path)
    return [tsv_path, json_path]
