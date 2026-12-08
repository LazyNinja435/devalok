"""Build the plugin's portable archive from the repository source editions."""

import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


def build(sources: Path, target: Path) -> None:
    metadata = (sources / "editions.json").read_bytes()
    editions = json.loads(metadata)
    files = {"editions.json": metadata}
    for edition in editions.values():
        for entry in edition["files"]:
            data = (sources / entry["path"]).read_bytes()
            if hashlib.sha256(data).hexdigest() != entry["sha256"]:
                raise ValueError(f"Source changed without a new edition snapshot: {entry['path']}")
            files[entry["path"]] = data

    staging = target.with_suffix(".tmp")
    with ZipFile(staging, "w", compression=ZIP_DEFLATED, compresslevel=9) as bundle:
        for name, data in sorted(files.items()):
            entry = ZipInfo(name)
            bundle.writestr(entry, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    staging.replace(target)


if __name__ == "__main__":
    directory = Path(__file__).resolve().parent
    build(directory.parents[2] / "sources", directory / "corpus.zip")
