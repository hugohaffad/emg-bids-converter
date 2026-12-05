"""End-to-end: ultrasound images (DICOM, PNG, TIFF) added to a dataset -> bids-validator.

Runs without data files: the images are minimal files with the signature of their format.
"""

import pytest

from emg_bids_converter.api import convert_ultrasound, create_dataset
from emg_bids_converter.models.emg.entities import Entities
from emg_bids_converter.models.ultrasound.entities import Entities as UltrasoundEntities
from emg_bids_converter.writers.dataset import add_recording

PNG = b"\x89PNG\r\n\x1a\n" + bytes(16)
TIFF = b"II*\x00" + bytes(16)
DICOM = bytes(128) + b"DICM" + bytes(16)


def test_ultrasound_images_are_added_as_unspecified_raw_data(tmp_path, synthetic_recording, bids_validator):
    root = tmp_path / "ds"
    create_dataset(root, "Ultrasound end-to-end test")
    add_recording(root, Entities(subject="01", session="01", task="mvc"), synthetic_recording())

    # Format recognised from the content: a DICOM file without extension, a PNG named .PNG
    (tmp_path / "IM0001").write_bytes(DICOM)
    (tmp_path / "vl.PNG").write_bytes(PNG)
    (tmp_path / "tibialis.tiff").write_bytes(TIFF)
    written = convert_ultrasound(root, tmp_path / "IM0001", UltrasoundEntities(subject="01", session="01", acquisition="rf"))
    convert_ultrasound(root, tmp_path / "vl.PNG", UltrasoundEntities(subject="01", session="01", acquisition="vl"))
    convert_ultrasound(root, tmp_path / "tibialis.tiff", UltrasoundEntities(subject="02"))

    assert written[0] == root / "sub-01/ses-01/us/sub-01_ses-01_acq-rf_us.dcm"
    assert written[0].read_bytes() == DICOM
    assert (root / "sub-01/ses-01/us/sub-01_ses-01_acq-vl_us.png").read_bytes() == PNG
    assert (root / "sub-02/us/sub-02_us.tif").read_bytes() == TIFF
    assert (root / ".bidsignore").read_text(encoding="utf-8") == "sub-*/**/us\n"
    assert (root / "participants.tsv").read_text(encoding="utf-8").splitlines() == ["participant_id", "sub-01", "sub-02"]

    # Refused before anything is written
    with pytest.raises(FileExistsError):  # same entities, whatever the format
        convert_ultrasound(root, tmp_path / "vl.PNG", UltrasoundEntities(subject="01", session="01", acquisition="rf"))
    (tmp_path / "notes.txt").write_text("not an image")
    with pytest.raises(ValueError, match="not a DICOM, PNG or TIFF file"):
        convert_ultrasound(root, tmp_path / "notes.txt", UltrasoundEntities(subject="03"))
    with pytest.raises(ValueError, match="acquisition"):
        UltrasoundEntities(subject="01", acquisition="vastus_lateralis")
    with pytest.raises(FileNotFoundError, match="create the dataset"):
        convert_ultrasound(tmp_path / "nothing", tmp_path / "vl.PNG", UltrasoundEntities(subject="01"))
    assert not (root / "sub-03").exists()

    bids_validator(root)


def test_cli_add_ultrasound(tmp_path, capsys):
    """emg-bids init, then emg-bids add-ultrasound"""
    from emg_bids_converter.cli import main

    root = tmp_path / "ds"
    (tmp_path / "IM0001").write_bytes(DICOM)
    assert main(["init", str(root), "--name", "Ultrasound CLI test", "--author", "Test Author"]) == 0
    assert main(["add-ultrasound", str(root), str(tmp_path / "IM0001"), "--subject", "01", "--acquisition", "vl"]) == 0
    assert (root / "sub-01/us/sub-01_acq-vl_us.dcm").read_bytes() == DICOM
    assert main(["add-ultrasound", str(root), str(tmp_path / "IM0001"), "--subject", "01", "--acquisition", "v_l"]) == 1
    assert "invalid acquisition" in capsys.readouterr().err
