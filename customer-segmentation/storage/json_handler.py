import json
from pathlib import Path
from typing import Any


def load_json(file_path: Path, default: Any = None) -> Any:
    """Read data from a JSON file."""

    path = Path(file_path)

    if not path.exists():
        return default

    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def save_json(file_path: Path, data: Any) -> None:
    """Save data into a JSON file."""

    path = Path(file_path)

    # Create the parent folder if it doesn't exist
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4, ensure_ascii=False)

# json.dump()	Python data → JSON file
# json.load()	JSON file -> Python data