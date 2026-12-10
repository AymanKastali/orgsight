"""The file extension an outline is chosen by."""

from pathlib import PurePosixPath


def file_extension(path: str) -> str:
    """Lower-cased, so `CLIENT.PY` is outlined as `client.py` is; empty for `Dockerfile`."""
    return PurePosixPath(path).suffix.lower()
