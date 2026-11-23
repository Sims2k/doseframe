"""Validate the source identity and exact distribution bytes for a release."""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import stat
import subprocess
import tarfile
import tomllib
import zipfile
from email import policy
from email.parser import BytesParser
from pathlib import Path

STABLE = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
SHA = re.compile(r"[0-9a-f]{40}")
# SHA-256 of the complete approved MIT license, with LF line endings.
MIT_LICENSE_SHA256 = "acc447b77a2b5cf91000eb31e946819c192b7f673af293cb86b9de0c3c190ba9"


def version_for(tag: str) -> str:
    if not tag.startswith("v") or not STABLE.fullmatch(tag[1:]):
        raise ValueError(f"expected a stable version tag: {tag}")
    return tag[1:]


def source_version(source: bytes) -> str | None:
    versions = [
        node.value.value
        for node in ast.parse(source).body
        if isinstance(node, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == "__version__" for t in node.targets)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    ]
    return versions[0] if len(versions) == 1 else None


def check_identity(tag: str, sha: str, recorded_sha: str | None = None) -> str:
    version = version_for(tag)
    if not SHA.fullmatch(sha) or (recorded_sha is not None and recorded_sha != sha):
        raise ValueError("invalid or mismatched release commit")
    try:

        def git(*args: str) -> str:
            return subprocess.check_output(["git", *args], text=True).strip()

        if (
            git("rev-parse", f"refs/tags/{tag}^{{commit}}") != sha
            or git("rev-parse", "HEAD") != sha
        ):
            raise ValueError("tag, checkout and event commit must match")
        git("merge-base", "--is-ancestor", sha, "refs/remotes/origin/main")
    except subprocess.CalledProcessError as exc:
        raise ValueError("release commit must be tagged and on origin/main") from exc
    package = Path("packages/doseframe")
    if (
        tomllib.loads((package / "pyproject.toml").read_text())["project"]["version"] != version
        or source_version((package / "src/doseframe/__init__.py").read_bytes()) != version
    ):
        raise ValueError("source versions must match the tag")
    return version


def filenames(version: str) -> tuple[str, str]:
    if not STABLE.fullmatch(version):
        raise ValueError(f"invalid distribution version: {version}")
    return f"doseframe-{version}-py3-none-any.whl", f"doseframe-{version}.tar.gz"


def local_hashes(dist: Path, version: str) -> dict[str, str]:
    expected = set(filenames(version))
    files = list(dist.iterdir())
    if {p.name for p in files} != expected or any(p.is_symlink() or not p.is_file() for p in files):
        raise ValueError(f"expected only these two distribution files: {sorted(expected)}")
    hashes = {}
    for path in files:
        with path.open("rb") as stream:
            hashes[path.name] = hashlib.file_digest(stream, "sha256").hexdigest()
    return hashes


def check_members(names: list[str], required: set[str], source_root: str) -> None:
    if len(names) != len(set(names)) or not required <= set(names):
        raise ValueError("archive has duplicate entries or missing required files")
    for name in names:
        if name not in required and not re.fullmatch(
            re.escape(source_root) + r"(?:[a-zA-Z][a-zA-Z0-9_]*/)*[a-zA-Z_][a-zA-Z0-9_]*\.py",
            name,
        ):
            raise ValueError(f"unexpected or unsafe archive member: {name}")


def check_metadata(raw: bytes, version: str) -> None:
    metadata = BytesParser(policy=policy.default).parsebytes(raw)
    for field, expected in {
        "Name": "doseframe",
        "Version": version,
        "Author": "Simon Bernbeck",
        "Requires-Python": ">=3.13",
        "License-Expression": "MIT",
        "License-File": "LICENSE",
    }.items():
        if metadata.get_all(field) != [expected]:
            raise ValueError(f"invalid distribution metadata: {field}")
    classifiers = metadata.get_all("Classifier", [])
    if (
        {"Development Status :: 3 - Alpha", "Typing :: Typed"} - set(classifiers)
        or any(value.startswith("License ::") for value in classifiers)
        or any(
            field in metadata
            for field in ("Requires-Dist", "Project-URL", "Home-page", "Author-email")
        )
    ):
        raise ValueError(
            "distribution classifiers, dependencies, links or author email "
            "violate the package contract"
        )


def valid_license(raw: bytes) -> bool:
    return hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest() == MIT_LICENSE_SHA256


def check_archives(dist: Path, version: str) -> dict[str, str]:
    hashes = local_hashes(dist, version)
    wheel, sdist = filenames(version)
    info = f"doseframe-{version}.dist-info/"
    with zipfile.ZipFile(dist / wheel) as archive:
        if any(
            m.orig_filename != m.filename
            or stat.S_IFMT(m.external_attr >> 16) not in (0, stat.S_IFREG)
            or m.is_dir()
            for m in archive.infolist()
        ):
            raise ValueError("wheel contains an unsafe or non-regular file")
        check_members(
            archive.namelist(),
            {
                "doseframe/py.typed",
                "doseframe/__init__.py",
                info + "METADATA",
                info + "RECORD",
                info + "WHEEL",
                info + "licenses/LICENSE",
            },
            "doseframe/",
        )
        check_metadata(archive.read(info + "METADATA"), version)
        if (
            not valid_license(archive.read(info + "licenses/LICENSE"))
            or source_version(archive.read("doseframe/__init__.py")) != version
        ):
            raise ValueError("wheel license or source version is invalid")

    root = f"doseframe-{version}/"
    with tarfile.open(dist / sdist, "r:gz") as archive:
        members = archive.getmembers()
        if any(not member.isfile() for member in members):
            raise ValueError("source archive contains a non-regular file")
        check_members(
            [m.name for m in members],
            {
                root + name
                for name in (
                    "src/doseframe/py.typed",
                    "src/doseframe/__init__.py",
                    "PKG-INFO",
                    "LICENSE",
                    "README.md",
                    "pyproject.toml",
                )
            },
            root + "src/doseframe/",
        )

        def read(name: str) -> bytes:
            stream = archive.extractfile(root + name)
            if stream is None:
                raise ValueError(f"missing regular file: {name}")
            with stream:
                return stream.read()

        check_metadata(read("PKG-INFO"), version)
        if (
            not valid_license(read("LICENSE"))
            or source_version(read("src/doseframe/__init__.py")) != version
            or tomllib.loads(read("pyproject.toml").decode())["project"]["version"] != version
        ):
            raise ValueError("source archive license or version is invalid")
    return hashes


def checksum_lines(tag: str, sha: str, hashes: dict[str, str]) -> list[str]:
    if not SHA.fullmatch(sha):
        raise ValueError("invalid checksum commit")
    return [
        f"# tag: {tag}",
        f"# commit: {sha}",
        *(f"{hashes[name]}  {name}" for name in sorted(hashes)),
    ]


def check_checksums(dist: Path, checksums: Path, tag: str, sha: str) -> dict[str, str]:
    hashes = local_hashes(dist, version_for(tag))
    lines = checksums.read_text().splitlines()
    expected = checksum_lines(tag, sha, hashes)
    if lines[:2] != expected[:2] or sorted(lines[2:]) != sorted(expected[2:]):
        raise ValueError("SHA256SUMS must match the tag, commit and both original files")
    return hashes


def verify_hashes(dist: Path, checksums: Path, index_json: Path, tag: str, sha: str) -> None:
    hashes = check_checksums(dist, checksums, tag, sha)
    try:
        files = json.loads(index_json.read_text())["urls"]
        remote = {entry["filename"]: entry["digests"]["sha256"] for entry in files}
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("invalid index JSON") from exc
    if not isinstance(files, list) or len(files) != len(hashes) or remote != hashes:
        raise ValueError("index filenames or hashes do not match both original files")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    for operation in ("identity", "archives", "hashes"):
        command = commands.add_parser(operation)
        command.add_argument("--tag", required=True)
        command.add_argument("--sha", required=True)
        if operation != "identity":
            command.add_argument("--dist", required=True, type=Path)
            command.add_argument("--checksums", required=True, type=Path)
        if operation == "hashes":
            command.add_argument("--index-json", required=True, type=Path)
    args = parser.parse_args()
    try:
        version = check_identity(args.tag, args.sha)
        if args.operation == "archives":
            hashes = check_archives(args.dist, version)
            with args.checksums.open("x") as stream:
                stream.write("\n".join(checksum_lines(args.tag, args.sha, hashes)) + "\n")
        elif args.operation == "hashes":
            verify_hashes(args.dist, args.checksums, args.index_json, args.tag, args.sha)
        else:
            print(version)
    except (
        ValueError,
        OSError,
        KeyError,
        SyntaxError,
        tarfile.TarError,
        zipfile.BadZipFile,
    ) as exc:
        parser.exit(1, f"release check failed: {exc}\n")


if __name__ == "__main__":
    main()
