<h1 align="center">
    <picture>
        <source media="(prefers-color-scheme: dark)" srcset="assets/emg_bids_banner_dark.svg">
        <source media="(prefers-color-scheme: light)" srcset="assets/emg_bids_banner_light.svg">
        <img alt="EMG-BIDS Converter" src="assets/emg_bids_banner_light.svg" width="600">
    </picture>
</h1>

EMG-BIDS Converter is an open-source Python package for converting electromyography (EMG) recordings from proprietary
formats to the Brain Imaging Data Structure (BIDS) standard, following the EMG-BIDS extension
(Shirazi et al., 2026).

## Supported formats

| Format | Manufacturer | Extension |
|--------|--------------|-----------|
| OTB4   | OT Bioelettronica | `.otb4` |

## Installation

Requires Python 3.12 or later and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/hugohaffad/emg-bids-converter.git
cd emg-bids-converter
uv sync
```

## Quick Start

Create an empty dataset, then add recordings one by one:

```bash
uv run emg-bids init my_dataset --name "My study" --author "J. Doe" --license CC-BY-4.0

uv run emg-bids add my_dataset recordings/S01_mvc1.otb4 --subject 01 --task mvc --run 1 --emg-reference "patella"
uv run emg-bids add my_dataset recordings/S01_mvc2.otb4 --subject 01 --task mvc --run 2 --emg-reference "patella"
```

This produces:

```
my_dataset/
├── README.md
├── dataset_description.json
├── participants.json
├── participants.tsv
└── sub-01/
    └── emg/
        ├── sub-01_task-mvc_run-1_channels.tsv
        ├── sub-01_task-mvc_run-1_emg.bdf
        ├── sub-01_task-mvc_run-1_emg.json
        └── ...
```

Optional entities: `--session`, `--acquisition`, `--recording`. The power line frequency defaults to 50 Hz
(`--powerline-frequency 60` otherwise). `--task-description` and `--emg-ground` fill the `TaskDescription` and
`EMGGround` of `*_emg.json`. Run `uv run emg-bids add --help` for all options.

Auxiliary inputs (e.g. a torque or force sensor plugged into AUX 1) are kept in the same file as `MISC` channels
of group `AUX1`, `AUX2`..., in their own units and at their own sampling frequency (`sampling_frequency` column of
`channels.tsv`). The file does not say what sensor an input was plugged into: describe it with
`--aux-description AUX1=torque`.

Check the result with the [BIDS validator](https://github.com/bids-standard/bids-validator):

```bash
bids-validator my_dataset
```

## Ultrasound images

Ultrasound is not a BIDS datatype. Ultrasound images (DICOM, PNG or TIFF, recognised from their content) are kept in
their own format as unspecified raw data, in a `us/` folder that `.bidsignore` hides from the validator. Their names
follow the `*_photo` files of EMG; `--acquisition` tells apart the images of one session (e.g. the muscle imaged):

```bash
uv run emg-bids add-ultrasound my_dataset ultrasound/S01_vl.dcm --subject 01 --acquisition vl
```

This adds `sub-01/us/sub-01_acq-vl_us.dcm`.

## Motor unit decompositions

Motor units saved by [emg-studio](https://github.com/hugohaffad/emg-studio) (`emg_studio.io.save_units`) are added
to a derivative dataset, laid out as in the [MUnitQuest tutorial](https://munitquest.github.io/walkthrough/): one
events file per recording, one row per discharge.

```bash
uv run emg-bids init-derivative my_dataset --pipeline-version 0.2.0
uv run emg-bids add-decomposition my_dataset decompositions/S01_mvc1.npz --subject 01 --task mvc --run 1
```

This produces:

```
my_dataset/derivatives/motor-unit-decomposition/
├── dataset_description.json
└── sub-01/
    └── emg/
        ├── sub-01_task-mvc_run-1_desc-decomposition_events.json
        └── sub-01_task-mvc_run-1_desc-decomposition_events.tsv
```

The columns are `onset` (s), `duration` (0), `sample`, `unit_id` (unique across the grids of the recording),
`event_type` (`motor-unit-spike`) and `group` (the grid, as named in the recording's `channels.tsv`). The
decomposition must have the sampling frequency of the recording, and its groups must be in the recording's
`channels.tsv`. BIDS does not specify EMG derivatives yet: `bids-validator` skips `derivatives/` unless run with `-r`.

## Graphical interface

```bash
uv run emg-bids-gui
```

⚠️ The graphical interface is under development ⚠️

## Python API

```python
from pathlib import Path

from emg_bids_converter.api import convert_recording, create_dataset
from emg_bids_converter.models.emg.entities import Entities

root = Path("my_dataset")
create_dataset(root, "My study", authors=["J. Doe"], license="CC-BY-4.0")
convert_recording(root, Path("recordings/S01_mvc1.otb4"), Entities(subject="01", task="mvc", run="1"),
                  emg_reference="patella")
```

To convert a whole folder, `emg_bids_converter.batch` finds the recordings with path patterns such as
`{subject}/**/{task}_{run}.otb4`, and `api.add_recordings` converts the resulting plan after checking it.

## Development

```bash
uv run pytest
```

## References

Shirazi, S. Y., McCloy, D., Oostenveld, R., Boonstra, T., Larson, E., Welzel, J., Gau, R., Markiewicz, C. J.,
Posella, S., Horschig, J. M., Klotz, T., Gramfort, A., & Delorme, A. (2026). EMG-BIDS: an extension to the Brain
Imaging Data Structure for electromyography. *bioRxiv*, 2026.07.21.739911.
https://doi.org/10.64898/2026.07.21.739911

## Author and citation

EMG-BIDS Converter is developed by Hugo Haffad at the ToNIC laboratory (Univ Toulouse, Inserm, UMR 1214, Toulouse, France) under the supervision of Prof. David Amarantini and Prof. David Gasq.

If you use this software in your research, please cite it: use the *Cite this repository* button on GitHub, or see [CITATION.cff](CITATION.cff).

## License

[MIT](LICENSE)
