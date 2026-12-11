"""Builds repo archives shaped like the ones GitHub serves."""

import gzip
import io
import tarfile

SHA = "4e111271b1494995708a9e878a10829b5e10c7ba"
TOP_FOLDER = f"pallets-markupsafe-{SHA[:7]}"


def an_archive(files: dict[str, bytes], links: dict[str, str] | None = None) -> bytes:
    """A gzip-compressed tar holding each file, then each link, under GitHub's top folder."""
    tar_bytes = io.BytesIO()
    with tarfile.open(
        fileobj=tar_bytes, mode="w", format=tarfile.PAX_FORMAT, pax_headers={"comment": SHA}
    ) as tar:
        folder = tarfile.TarInfo(f"{TOP_FOLDER}/")
        folder.type = tarfile.DIRTYPE
        tar.addfile(folder)
        for path, content in files.items():
            member = tarfile.TarInfo(f"{TOP_FOLDER}/{path}")
            member.size = len(content)
            tar.addfile(member, io.BytesIO(content))
        for path, target in (links or {}).items():
            link = tarfile.TarInfo(f"{TOP_FOLDER}/{path}")
            link.type = tarfile.SYMTYPE
            link.linkname = target
            tar.addfile(link)
    return gzip.compress(tar_bytes.getvalue())
