"""Command-line interface.

    emg-bids init <dataset_dir> --name <name> [--author <name>]... [--license <license>]
    emg-bids add <dataset_dir> <recording_file> --subject <label> --task <label> --emg-reference <text> [...]
    emg-bids add-ultrasound <dataset_dir> <image_file> --subject <label> [--session <label>] [--acquisition <label>]
    emg-bids init-derivative <dataset_dir> [--pipeline <name>] [--pipeline-version <version>] [...]
    emg-bids add-decomposition <dataset_dir> <units_file> --subject <label> --task <label> [--pipeline <name>] [...]
"""

import argparse
import sys
from importlib.metadata import version
from pathlib import Path

from .api import (
    PACKAGE,
    convert_decomposition,
    convert_recording,
    convert_ultrasound,
    create_dataset,
    create_derivative,
)
from .models.emg.entities import Entities
from .models.ultrasound.entities import Entities as UltrasoundEntities
from .readers import READERS

# Derivative dataset of the motor unit decompositions, named as in MUnitQuest
DECOMPOSITION_PIPELINE = "motor-unit-decomposition"


def _add_recording_entities(command: argparse.ArgumentParser) -> None:
    """Add the options giving the entities of an EMG recording"""
    command.add_argument("--subject", required=True, help="sub-<label>")
    command.add_argument("--task", required=True, help="task-<label>")
    command.add_argument("--session", help="ses-<label>")
    command.add_argument("--acquisition", help="acq-<label>")
    command.add_argument("--run", help="run-<index>")
    command.add_argument("--recording", help="recording-<label>")


def _recording_entities(args: argparse.Namespace) -> Entities:
    return Entities(subject=args.subject, task=args.task, session=args.session, acquisition=args.acquisition,
                    run=args.run, recording=args.recording)


def _aux_description(text: str) -> tuple[str, str]:
    """Parse GROUP=TEXT, e.g. AUX1=torque"""
    group, separator, description = text.partition("=")
    if not separator or not group or not description:
        raise argparse.ArgumentTypeError(f"expected GROUP=TEXT, e.g. AUX1=torque, got {text!r}")
    return group, description


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="emg-bids", description="Convert EMG recordings to an EMG-BIDS dataset.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {version(PACKAGE)}")
    commands = parser.add_subparsers(dest="command", required=True)

    init = commands.add_parser("init", help="create an empty BIDS dataset")
    init.add_argument("root", type=Path, help="dataset directory to create (must not exist or be empty)")
    init.add_argument("--name", required=True, help="dataset_description.json Name")
    init.add_argument("--author", action="append", dest="authors", metavar="NAME",
                      help="dataset_description.json Authors; repeat for each author")
    init.add_argument("--license", help="dataset_description.json License, e.g. CC-BY-4.0")

    add = commands.add_parser("add", help="add one recording to a dataset created with init")
    add.add_argument("root", type=Path, help="dataset directory")
    add.add_argument("file", type=Path, help=f"recording file ({', '.join(sorted(READERS))})")
    _add_recording_entities(add)
    add.add_argument("--emg-reference", required=True, help="*_emg.json EMGReference")
    add.add_argument("--emg-ground", help="*_emg.json EMGGround, e.g. the place of the ground electrode")
    add.add_argument("--task-description", help="*_emg.json TaskDescription")
    add.add_argument("--powerline-frequency", type=float, default=50.0,
                     help="*_emg.json PowerLineFrequency in Hz (default: 50)")
    add.add_argument("--aux-description", action="append", dest="aux_descriptions", metavar="GROUP=TEXT",
                     type=_aux_description, default=[],
                     help="channels.tsv description of an auxiliary input, e.g. AUX1=torque; repeat for each input")

    ultrasound = commands.add_parser("add-ultrasound", help="add one ultrasound image (DICOM, PNG or TIFF)")
    ultrasound.add_argument("root", type=Path, help="dataset directory")
    ultrasound.add_argument("file", type=Path, help="image file")
    ultrasound.add_argument("--subject", required=True, help="sub-<label>")
    ultrasound.add_argument("--session", help="ses-<label>")
    ultrasound.add_argument("--acquisition", help="acq-<label>, e.g. the muscle imaged")

    derivative = commands.add_parser("init-derivative",
                                     help="create an empty derivative dataset in <dataset_dir>/derivatives/<pipeline>")
    derivative.add_argument("root", type=Path, help="dataset directory")
    derivative.add_argument("--pipeline", default=DECOMPOSITION_PIPELINE,
                            help=f"name of the pipeline, and of its folder (default: {DECOMPOSITION_PIPELINE})")
    derivative.add_argument("--pipeline-version", help="GeneratedBy Version of the pipeline")
    derivative.add_argument("--pipeline-url", help="GeneratedBy CodeURL of the pipeline")
    derivative.add_argument("--pipeline-description", help="GeneratedBy Description of the pipeline")

    decomposition = commands.add_parser("add-decomposition",
                                        help="add the motor units of one recording (emg-studio .npz file)")
    decomposition.add_argument("root", type=Path, help="dataset directory")
    decomposition.add_argument("file", type=Path, help="motor units file written by emg_studio.io.save_units")
    decomposition.add_argument("--pipeline", default=DECOMPOSITION_PIPELINE,
                               help=f"derivative dataset to add to (default: {DECOMPOSITION_PIPELINE})")
    _add_recording_entities(decomposition)
    return parser


def _init(args: argparse.Namespace) -> None:
    create_dataset(args.root, args.name, authors=args.authors, license=args.license)
    print(f"Created dataset {args.name!r} in {args.root}")


def _add(args: argparse.Namespace) -> None:
    written = convert_recording(args.root, args.file, _recording_entities(args), args.emg_reference,
                                powerline_frequency=args.powerline_frequency,
                                aux_descriptions=dict(args.aux_descriptions),
                                task_description=args.task_description, emg_ground=args.emg_ground)
    print(f"Added {args.file.name} as sub-{args.subject} ({len(written)} files written)")


def _add_ultrasound(args: argparse.Namespace) -> None:
    entities = UltrasoundEntities(subject=args.subject, session=args.session, acquisition=args.acquisition)
    written = convert_ultrasound(args.root, args.file, entities)
    print(f"Added {args.file.name} as {written[0].relative_to(args.root)}")


def _init_derivative(args: argparse.Namespace) -> None:
    create_derivative(args.root, args.pipeline, pipeline_version=args.pipeline_version,
                      pipeline_url=args.pipeline_url, pipeline_description=args.pipeline_description)
    print(f"Created derivative dataset {args.pipeline!r} in {args.root / 'derivatives' / args.pipeline}")


def _add_decomposition(args: argparse.Namespace) -> None:
    written = convert_decomposition(args.root, args.pipeline, args.file, _recording_entities(args))
    print(f"Added {args.file.name} as {written[0].relative_to(args.root)}")


def main(argv: list[str] | None = None) -> int:
    """Entry point of the emg-bids command; returns the process exit code"""
    args = _parser().parse_args(argv)
    commands = {"init": _init, "add": _add, "add-ultrasound": _add_ultrasound,
                "init-derivative": _init_derivative, "add-decomposition": _add_decomposition}
    try:
        commands[args.command](args)
    except (OSError, ValueError, TypeError) as error:
        # Expected failures (invalid BIDS value, missing file, existing recording): a message, not a traceback
        print(f"emg-bids: error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
