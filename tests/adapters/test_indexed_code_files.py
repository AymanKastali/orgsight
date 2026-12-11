import pytest

from orgsight.adapters.indexed_code_files import (
    MAX_INDEXED_FILE_BYTES,
    is_indexed_content,
    is_indexed_path,
    is_indexed_size,
)


@pytest.mark.parametrize(
    "path",
    [
        "src/app.py",
        "main.go",
        "web/app.js",
        "web/App.jsx",
        "web/user.ts",
        "web/User.tsx",
        "README.md",
        "README.MD",
        "config.yaml",
        ".github/workflows/checks.yml",
        "Dockerfile",
        "docker/Dockerfile.dev",
        "dockerfile",
        "src/builder.py",
        "docs/build.md",
        "src/distribution/setup.py",
    ],
)
def test_a_file_of_a_chunked_type_is_indexed(path):
    assert is_indexed_path(path)


@pytest.mark.parametrize(
    "path",
    [
        "logo.png",
        "uv.lock",
        "package-lock.json",
        "go.sum",
        "Makefile",
        "notes.txt",
        "Dockerfile-old",
    ],
)
def test_a_file_of_another_type_is_not_indexed(path):
    assert not is_indexed_path(path)


@pytest.mark.parametrize(
    "path",
    [
        "vendor/lib.go",
        "web/node_modules/x.js",
        "dist/app.js",
        "pkg/build/out.py",
        "third_party/a.py",
        ".git/hooks/x.py",
        "web/Node_Modules/x.js",
    ],
)
def test_a_file_under_a_vendored_or_built_folder_is_not_indexed(path):
    assert not is_indexed_path(path)


@pytest.mark.parametrize(
    "path",
    [
        "api_pb2.py",
        "API_PB2.PY",
        "api.pb.go",
        "jquery.min.js",
        "types.generated.ts",
        "pnpm-lock.yaml",
        "web/pnpm-lock.yaml",
    ],
)
def test_a_generated_or_lock_file_is_not_indexed(path):
    assert not is_indexed_path(path)


def test_a_file_at_the_size_limit_is_indexed_and_one_byte_more_is_not():
    assert is_indexed_size(MAX_INDEXED_FILE_BYTES)
    assert not is_indexed_size(MAX_INDEXED_FILE_BYTES + 1)


@pytest.mark.parametrize("content", [b"x = 1\n", "café = 1\n".encode()])
def test_text_is_indexed(content):
    assert is_indexed_content(content)


@pytest.mark.parametrize("content", [b"\xff\xfe\x00x", b"a\x00b", b"", b" \n\t\n"])
def test_binary_and_blank_content_is_not_indexed(content):
    assert not is_indexed_content(content)
