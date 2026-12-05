"""Build the filenames of derivative files from the entities of their source recording"""

from ...core import check_entity
from ...models.emg.entities import Entities
from ..emg.naming import build_filename


def build_derivative_filename(entities: Entities, desc: str, suffix: str, extension: str) -> str:
    """Build <source-entities>_desc-<desc>_<suffix><extension>.

    The source entities are those of the recording's *_emg file: its filename without suffix and extension.
    """
    check_entity("description", desc)
    source_entities = build_filename(entities, "emg", "").removesuffix("_emg")
    return f"{source_entities}_desc-{desc}_{suffix}{extension}"
