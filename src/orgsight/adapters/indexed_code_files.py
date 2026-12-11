"""Which files of a repo are indexed as code.

The size is known before a file's bytes are read, so each rule is asked on its own: the path,
then the size, then the content.
"""

from fnmatch import fnmatchcase
from pathlib import PurePosixPath

from orgsight.adapters.file_extension import file_extension

MAX_INDEXED_FILE_BYTES = 200_000
INDEXED_EXTENSIONS = frozenset({".py", ".go", ".js", ".jsx", ".ts", ".tsx", ".md", ".yaml", ".yml"})
DOCKERFILE_NAME = "dockerfile"
DOCKERFILE_VARIANT_PREFIX = f"{DOCKERFILE_NAME}."
SKIPPED_FOLDERS = frozenset({"vendor", "node_modules", "dist", "build", "third_party", ".git"})
GENERATED_FILE_PATTERNS = ("*_pb2.py", "*.pb.go", "*.min.js", "*.generated.*", "pnpm-lock.yaml")
# A binary file can be valid UTF-8 by accident; a NUL is the usual sign it is not text, as in git.
NUL = b"\x00"


def is_indexed_path(path: str) -> bool:
    """A file of a type we chunk, outside vendored or built folders, and not generated.
    Names are compared without regard to case."""
    lower_case_path = PurePosixPath(path.lower())
    return (
        _is_chunked_type(lower_case_path)
        and not _is_in_skipped_folder(lower_case_path)
        and not _is_generated(lower_case_path.name)
    )


def is_indexed_size(byte_count: int) -> bool:
    return byte_count <= MAX_INDEXED_FILE_BYTES


def is_indexed_content(content: bytes) -> bool:
    """Text that is not blank: an empty `__init__.py` gives no Chunk."""
    return NUL not in content and _is_utf8(content) and not _is_blank(content.decode())


def _is_utf8(content: bytes) -> bool:
    try:
        content.decode()
    except UnicodeDecodeError:
        return False
    return True


def _is_blank(text: str) -> bool:
    return text.strip() == ""


def _is_chunked_type(path: PurePosixPath) -> bool:
    return file_extension(str(path)) in INDEXED_EXTENSIONS or _is_dockerfile(path.name)


def _is_dockerfile(file_name: str) -> bool:
    return file_name == DOCKERFILE_NAME or file_name.startswith(DOCKERFILE_VARIANT_PREFIX)


def _is_in_skipped_folder(path: PurePosixPath) -> bool:
    return any(folder in SKIPPED_FOLDERS for folder in path.parent.parts)


def _is_generated(file_name: str) -> bool:
    return any(fnmatchcase(file_name, pattern) for pattern in GENERATED_FILE_PATTERNS)
