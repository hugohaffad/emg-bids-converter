from dataclasses import dataclass

# Formats kept as they are, each recognised by its file signature: PNG, TIFF (little- or big-endian) and
# DICOM (a Part 10 file: a 128-byte preamble, then "DICM")
FORMATS = {
    ".dcm": lambda data: data[128:132] == b"DICM",
    ".png": lambda data: data.startswith(b"\x89PNG\r\n\x1a\n"),
    ".tif": lambda data: data[:4] in (b"II*\x00", b"MM\x00*"),
}


@dataclass(frozen=True, eq=False, repr=False)
class Image:
    """One ultrasound image (*_us.<extension>): the bytes of the file and the extension of its format"""
    data: bytes
    extension: str

    def __post_init__(self) -> None:
        if self.extension not in FORMATS:
            raise ValueError(f"invalid extension {self.extension!r}: must be one of {sorted(FORMATS)}")
        if not FORMATS[self.extension](self.data):
            raise ValueError(f"the data is not a {self.extension} file")
