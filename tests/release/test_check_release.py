from __future__ import annotations

import hashlib
import io
import json
import subprocess
import tarfile
import zipfile
from pathlib import Path

import pytest

from scripts.check_release import check_archives, check_identity, verify_hashes

TAG = "v0.1.0"
VERSION = "0.1.0"
SHA = "a" * 40
WHEEL = "doseframe-0.1.0-py3-none-any.whl"
SDIST = "doseframe-0.1.0.tar.gz"
METADATA = """Metadata-Version: 2.4
Name: doseframe
Version: 0.1.0
Author: Simon Bernbeck
Requires-Python: >=3.13
License-Expression: MIT
License-File: LICENSE
Classifier: Development Status :: 3 - Alpha
Classifier: Typing :: Typed
"""
LICENSE = (Path(__file__).resolve().parents[2] / "packages/doseframe/LICENSE").read_bytes()
INIT = b'__version__ = "0.1.0"\n'


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    git("init", "-b", "main")
    git("config", "user.name", "Release test")
    git("config", "user.email", "release@example.invalid")
    package = tmp_path / "packages/doseframe"
    init = package / "src/doseframe/__init__.py"
    init.parent.mkdir(parents=True)
    init.write_bytes(INIT)
    (package / "pyproject.toml").write_text('[project]\nversion = "0.1.0"\n')
    git("add", ".")
    git("commit", "-qm", "candidate")
    sha = git("rev-parse", "HEAD")
    git("update-ref", "refs/remotes/origin/main", sha)
    git("tag", "-am", "candidate", TAG)
    return sha, init


def test_identity_peels_annotated_tag(source):
    sha, _ = source
    assert check_identity(TAG, sha, sha) == VERSION


@pytest.mark.parametrize("tag", ["v01.1.0", "v0.1", "v0.1.0rc1", "0.1.0"])
def test_invalid_tag(source, tag):
    with pytest.raises(ValueError, match="stable version tag"):
        check_identity(tag, source[0])


def test_moved_and_off_main_tag(source):
    sha, _ = source
    git("commit", "--allow-empty", "-qm", "unmerged")
    moved = git("rev-parse", "HEAD")
    git("tag", "-f", TAG)
    with pytest.raises(ValueError, match="must match"):
        check_identity(TAG, sha)
    with pytest.raises(ValueError, match="origin/main"):
        check_identity(TAG, moved)
    git("update-ref", "refs/remotes/origin/main", moved)
    with pytest.raises(ValueError, match="mismatched release commit"):
        check_identity(TAG, moved, sha)


def test_source_version_mismatch(source):
    sha, init = source
    init.write_text('__version__ = "0.2.0"\n')
    with pytest.raises(ValueError, match="source versions"):
        check_identity(TAG, sha)


def build_fixtures(path, fault=""):
    info = "doseframe-0.1.0.dist-info/"
    metadata = METADATA + ("Requires-Dist: requests\n" if fault == "dependency" else "")
    wheel = {
        "doseframe/__init__.py": INIT,
        "doseframe/py.typed": b"",
        info + "METADATA": metadata.encode(),
        info + "WHEEL": b"Wheel-Version: 1.0\nTag: py3-none-any\n",
        info + "RECORD": b"",
        info + "licenses/LICENSE": LICENSE,
    }
    if fault == "marker":
        del wheel["doseframe/py.typed"]
    if fault == "license":
        del wheel[info + "licenses/LICENSE"]
    if fault == "truncated-wheel-license":
        wheel[info + "licenses/LICENSE"] = LICENSE.split(b"Permission", 1)[0]
    if fault == "traversal":
        wheel["doseframe/../hidden.py"] = b""
    with zipfile.ZipFile(path / WHEEL, "w") as archive:
        for name, content in wheel.items():
            archive.writestr(name, content)
    source = [
        ("src/doseframe/__init__.py", INIT),
        ("src/doseframe/py.typed", b""),
        ("PKG-INFO", METADATA.encode()),
        ("README.md", b"README"),
        (
            "LICENSE",
            LICENSE.split(b"Permission", 1)[0] if fault == "truncated-source-license" else LICENSE,
        ),
        ("pyproject.toml", b'[project]\nversion = "0.1.0"\n'),
    ]
    if fault == "tests":
        source.append(("tests/test_release.py", b""))
    if fault == "duplicate":
        source.append(source[0])
    with tarfile.open(path / SDIST, "w:gz") as archive:
        for name, content in source:
            member = tarfile.TarInfo("doseframe-0.1.0/" + name)
            member.size = len(content)
            archive.addfile(member, io.BytesIO(content))
        if fault == "link":
            member = tarfile.TarInfo("doseframe-0.1.0/src/doseframe/link.py")
            member.type = tarfile.SYMTYPE
            member.linkname = "__init__.py"
            archive.addfile(member)


def test_archives_accept_expected_distributions(tmp_path):
    build_fixtures(tmp_path)
    assert set(check_archives(tmp_path, VERSION)) == {WHEEL, SDIST}


@pytest.mark.parametrize(
    "fault",
    [
        "dependency",
        "marker",
        "license",
        "traversal",
        "tests",
        "duplicate",
        "link",
        "truncated-wheel-license",
        "truncated-source-license",
    ],
)
def test_archives_reject_invalid_members(tmp_path, fault):
    build_fixtures(tmp_path, fault)
    with pytest.raises(ValueError, match=r"archive|wheel|distribution"):
        check_archives(tmp_path, VERSION)


def test_wheel_rejects_a_nul_in_an_archive_name(tmp_path):
    build_fixtures(tmp_path)
    wheel = tmp_path / WHEEL
    with zipfile.ZipFile(wheel, "a") as archive:
        archive.writestr("doseframe/extra.pyX", b"")
    wheel.write_bytes(wheel.read_bytes().replace(b"doseframe/extra.pyX", b"doseframe/extra.py\x00"))
    with pytest.raises(ValueError, match="wheel"):
        check_archives(tmp_path, VERSION)


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


@pytest.mark.parametrize(
    "fault",
    [
        "",
        "hash-order",
        "missing",
        "digest",
        "duplicate",
        "extra",
        "json",
        "tag",
        "sha",
        "local",
        "path",
    ],
)
def test_verify_index_matches_original_bytes(tmp_path, fault):
    dist = tmp_path / "dist"
    dist.mkdir()
    lines = [
        f"# tag: {TAG if fault != 'tag' else 'v0.2.0'}",
        f"# commit: {SHA if fault != 'sha' else 'b' * 40}",
    ]
    files = []
    # v0.1.0 failed when the wheel hash sorted after the sdist hash; "hash-order" forces that.
    salt = 0
    while fault == "hash-order" and sha256(f"{WHEEL}{salt}") < sha256(f"{SDIST}{salt}"):
        salt += 1
    for name in (WHEEL, SDIST):
        content = f"{name}{salt}".encode() if fault == "hash-order" else name.encode()
        (dist / name).write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        lines.append(f"{digest}  {name}")
        files.append({"filename": name, "digests": {"sha256": digest}})
    if fault == "missing":
        files.pop()
    if fault == "digest":
        files[0]["digests"]["sha256"] = "0" * 64
    if fault == "duplicate":
        files.append(files[0])
    if fault == "extra":
        files.append({"filename": "extra.whl", "digests": {"sha256": "0" * 64}})
    if fault == "local":
        (dist / WHEEL).write_bytes(b"changed")
    if fault == "path":
        lines[-1] = lines[-1].replace(SDIST, "../" + SDIST)
    checksums = tmp_path / "SHA256SUMS"
    checksums.write_text("\n".join(lines) + "\n")
    index = tmp_path / "index.json"
    index.write_text("{" if fault == "json" else json.dumps({"urls": files}))
    if fault not in ("", "hash-order"):
        with pytest.raises(ValueError, match=r"index|SHA256SUMS"):
            verify_hashes(dist, checksums, index, TAG, SHA)
    else:
        verify_hashes(dist, checksums, index, TAG, SHA)
