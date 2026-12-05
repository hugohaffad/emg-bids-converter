"""Reader of ultrasound images: DICOM, PNG or TIFF files, recognised from their content whatever their name
(DICOM files often have no extension)"""

from pathlib import Path

from ..models.ultrasound.image import FORMATS, Image


def read(path: Path) -> Image:
    """Read an ultrasound image file as it is"""
    path = Path(path)
    data = path.read_bytes()
    found = [extension for extension, matches in FORMATS.items() if matches(data)]
    if not found:
        raise ValueError(f"{path.name}: not a DICOM, PNG or TIFF file")
    return Image(data=data, extension=found[0])
