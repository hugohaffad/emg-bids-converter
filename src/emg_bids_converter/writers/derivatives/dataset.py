"""Write the dataset-level files of a derivative dataset"""

from pathlib import Path

from ..dataset import write_dataset_description_json
from ...models.dataset_description import DatasetDescription


def derivative_root(root: Path, pipeline: str) -> Path:
    """Return root/derivatives/<pipeline>, the folder of one pipeline's derivative dataset"""
    return Path(root) / "derivatives" / pipeline


def init_derivative(root: Path, description: DatasetDescription) -> list[Path]:
    """Create an empty derivative dataset in root/derivatives/<pipeline>, root being a dataset created by init_dataset.

    <pipeline> is the Name of the first GeneratedBy entry: the specification says the folder name SHOULD match it.
    """
    if description.DatasetType != "derivative":
        raise ValueError(f"a derivative dataset needs DatasetType='derivative', got {description.DatasetType!r}")
    root = Path(root)
    if not (root / "dataset_description.json").is_file():
        raise FileNotFoundError(f"{root} has no dataset_description.json: create the dataset with init first")

    # rules.dataset_metadata.derivative_description: GeneratedBy is required (at least one entry) when
    # DatasetType is "derivative", so the model guarantees GeneratedBy[0] exists
    pipeline_root = derivative_root(root, description.GeneratedBy[0]["Name"])
    if pipeline_root.exists() and any(pipeline_root.iterdir()):
        raise FileExistsError(f"{pipeline_root} is not empty")
    pipeline_root.mkdir(parents=True, exist_ok=True)

    description_path = pipeline_root / "dataset_description.json"
    write_dataset_description_json(description, description_path)
    return [description_path]
