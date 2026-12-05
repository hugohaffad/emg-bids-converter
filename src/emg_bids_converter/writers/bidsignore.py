"""Write the .bidsignore file: gitignore-style patterns of the files bids-validator does not check"""

from pathlib import Path


def add_to_bidsignore(root: Path, pattern: str) -> Path:
    """Add a pattern to root/.bidsignore, unless it is already there; return the file's path"""
    path = Path(root) / ".bidsignore"
    lines = path.read_text(encoding="utf-8").splitlines() if path.is_file() else []
    if pattern not in lines:
        path.write_text("\n".join(lines + [pattern]) + "\n", encoding="utf-8")
    return path
