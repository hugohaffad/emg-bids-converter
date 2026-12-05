"""Build the paths of ultrasound images from their entities"""

from dataclasses import fields
from pathlib import Path

from ...core.schema import load
from ...models.ultrasound.entities import Entities

DATATYPE = "us"
SUFFIX = "us"


def build_filename(entities: Entities, extension: str) -> str:
    """Build sub-<label>[_ses-<label>][_acq-<label>]_us<extension>, the entities in the schema's order"""
    schema = load()
    values = {field.name: getattr(entities, field.name) for field in fields(entities)}
    parts = [
        f"{schema.objects.entities[entity].name}-{values[entity]}"
        for entity in schema.rules.entities
        if values.get(entity) is not None
    ]
    return "_".join(parts + [SUFFIX]) + extension


def build_directory(root: Path, entities: Entities) -> Path:
    """Return root/sub-<label>/[ses-<label>/]us"""
    directory = root / f"sub-{entities.subject}"
    if entities.session is not None:
        directory = directory / f"ses-{entities.session}"
    return directory / DATATYPE
