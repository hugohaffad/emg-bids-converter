"""Serialize dataclass models to TSV files, and read them back"""

import typing
from dataclasses import MISSING, asdict, fields
from pathlib import Path
from typing import Any, Sequence
import numpy as np

from ..core.schema import load


def _format(value: Any) -> str:
    """Convert a single cell value to its TSV representation"""
    if value is None:
        return "n/a"
    if isinstance(value, np.generic):
        value = value.item()
    text = str(value)
    if any(char in text for char in "\t\n\r"):
        raise ValueError(f"TSV value must not contain tabs or line breaks: {text!r}")
    return text


def _column_name(field: str) -> str:
    """Header of a field: its BIDS column name, or the field name itself for an additional column"""
    columns = load().objects.columns
    return columns[field].name if field in columns else field


def select_columns(rows: Sequence[Any], keep: Sequence[str] = (), cls: type | None = None) -> list[str]:
    """Field names written as columns: those with at least one value, plus those listed in `keep`.
    A table without rows keeps the fields of `cls` that have no default (its required columns) and those in `keep`.
    """
    if not rows:
        if cls is None:
            raise ValueError("Cannot select columns without rows: give the class of the rows")
        return [
            field.name for field in fields(cls)
            if field.name in keep or (field.default is MISSING and field.default_factory is MISSING)
        ]
    records = [asdict(row) for row in rows]
    return [
        name for name in records[0]
        if name in keep or any(record[name] is not None for record in records)
    ]


def write_tsv(rows: Sequence[Any], path: Path, keep: Sequence[str] = (), cls: type | None = None) -> None:
    """Write dataclass instances as the rows of a TSV file.
    A column whose values are all None is omitted, unless its name is listed in `keep`.
    Without rows, only the header is written, from the class of the rows `cls` (see select_columns).
    """
    columns = select_columns(rows, keep, cls)
    records = [asdict(row) for row in rows]
    header = [_column_name(name) for name in columns]
    lines = ["\t".join(header)]
    lines += ["\t".join(_format(record[name]) for name in columns) for record in records]
    with path.open("w", encoding="utf-8", newline="\n") as file:
        file.write("\n".join(lines) + "\n")


def _parse(text: str, annotation: Any) -> Any:
    """Convert one TSV cell back to the type of its field: n/a -> None, then str, float or int"""
    if text == "n/a":
        return None
    kinds = typing.get_args(annotation) or (annotation,)
    if str in kinds:
        return text
    if float in kinds:
        return float(text)
    if int in kinds:
        return int(text)
    return text


def read_tsv(path: Path, cls: type) -> list[Any]:
    """Read the rows of a TSV file written by write_tsv back into instances of the dataclass cls"""
    field_of = {_column_name(field.name): field.name for field in fields(cls)}
    hints = typing.get_type_hints(cls)

    lines = path.read_text(encoding="utf-8").splitlines()
    header = lines[0].split("\t")
    unknown = [column for column in header if column not in field_of]
    if unknown:
        raise ValueError(f"{path.name}: column(s) {unknown} are not fields of {cls.__name__}")

    rows = []
    for line in lines[1:]:
        cells = dict(zip(header, line.split("\t")))
        rows.append(cls(**{field_of[c]: _parse(text, hints[field_of[c]]) for c, text in cells.items()}))
    return rows
