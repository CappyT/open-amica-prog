"""Snapshot store: .oapimg files with a JSON sidecar in one directory.

Layout: `<id>.oapimg` holds the image, `<id>.json` holds the metadata. A snapshot exists only when
both files exist. Each file is written to a temporary name, synced and renamed, the image first and
the sidecar last, so a crash leaves at most an image without a sidecar, which `scan` reports.

Every operation holds an exclusive `flock` on `.lock` in the directory, so several stores (threads
or processes) on one directory do not interleave. Snapshots are ordered by `seq`, a counter kept in
the sidecar, not by the wall clock. A sidecar without `seq` has 0 and sorts before numbered ones.
"""

from __future__ import annotations

import fcntl
import json
import logging
import os
import re
import secrets
import threading
from collections.abc import Callable, Collection, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path

from open_amica_prog.image.image import ImageFormatError, ProgrammingImage
from open_amica_prog.image.segments import IMAGE_SIZE, SUPPORTED_FIRMWARE, SUPPORTED_WEB_VERSIONS

log = logging.getLogger(__name__)

AUTOMATIC_KEEP = 50
MAX_IMPORT_BYTES = 1024 * 1024

_ID = re.compile(r"[0-9a-f]{8}")
_TMP_PREFIX = ".tmp-"
_LOCK_NAME = ".lock"
_IMAGE_SUFFIX = ".oapimg"
_SIDECAR_SUFFIX = ".json"


class SnapshotKind(StrEnum):
    MANUAL = "manual"
    AUTOMATIC = "automatic"


class SnapshotError(Exception):
    pass


class SnapshotNotFoundError(SnapshotError):
    pass


class SnapshotCorruptError(SnapshotError):
    """The files of a listed snapshot do not hold a valid image that matches the sidecar."""


class SnapshotImportError(SnapshotError):
    """The imported bytes are not a valid .oapimg file that this app can store."""


class SnapshotIncompleteError(SnapshotError):
    """The image does not cover the whole programming, so it is not a restore point."""


@dataclass(frozen=True, slots=True)
class Snapshot:
    id: str
    created_at: datetime
    kind: SnapshotKind
    note: str
    sha256: str
    firmware: str
    hardware: str
    web_version: int
    seq: int = 0

    def to_json(self) -> dict[str, object]:
        return {
            "format": 1,
            "id": self.id,
            "seq": self.seq,
            "created_at": self.created_at.astimezone(UTC).isoformat(),
            "kind": self.kind.value,
            "note": self.note,
            "sha256": self.sha256,
            "firmware": self.firmware,
            "hardware": self.hardware,
            "web_version": self.web_version,
        }

    @classmethod
    def from_json(cls, raw: object) -> Snapshot:
        if not isinstance(raw, dict) or raw.get("format") != 1:
            raise ValueError("unsupported sidecar")
        created_at = datetime.fromisoformat(raw["created_at"])
        if created_at.tzinfo is None:
            raise ValueError("created_at is not timezone-aware")
        for key in ("id", "note", "sha256", "firmware", "hardware"):
            if not isinstance(raw[key], str):
                raise ValueError(f"{key} is not a string")
        seq = raw.get("seq", 0)
        web_version = raw["web_version"]
        for key, value in (("seq", seq), ("web_version", web_version)):
            if not isinstance(value, int) or isinstance(value, bool):
                raise ValueError(f"{key} is not an integer")
        return cls(
            id=raw["id"],
            created_at=created_at,
            kind=SnapshotKind(raw["kind"]),
            note=raw["note"],
            sha256=raw["sha256"],
            firmware=raw["firmware"],
            hardware=raw["hardware"],
            web_version=web_version,
            seq=seq,
        )


def _order(snapshot: Snapshot) -> tuple[int, datetime, str]:
    return snapshot.seq, snapshot.created_at, snapshot.id


@dataclass(frozen=True, slots=True)
class ScanProblem:
    """A file or a pair that `scan` skipped. `name` is a snapshot id or a file name."""

    name: str
    reason: str


@dataclass(frozen=True, slots=True)
class Scan:
    snapshots: tuple[Snapshot, ...]
    problems: tuple[ScanProblem, ...]


def _fsync_dir(directory: Path) -> None:
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_atomic(path: Path, data: bytes) -> None:
    tmp = path.with_name(f"{_TMP_PREFIX}{secrets.token_hex(4)}-{path.name}")
    try:
        with tmp.open("wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    _fsync_dir(path.parent)


def _now() -> datetime:
    return datetime.now(UTC)


def _require_complete(image: ProgrammingImage) -> None:
    covered = 0
    for start, length in sorted(image.ranges):
        if start > covered:
            break
        covered = max(covered, start + length)
    if covered < IMAGE_SIZE:
        raise SnapshotIncompleteError(
            f"the image covers {covered} of {IMAGE_SIZE} bytes; a snapshot must be complete"
        )


class SnapshotStore:
    def __init__(self, directory: str | Path, *, clock: Callable[[], datetime] = _now) -> None:
        self._dir = Path(directory)
        self._dir.mkdir(parents=True, exist_ok=True)
        self._clock = clock
        self._lock = threading.RLock()
        self._depth = 0
        self._fd = -1

    @contextmanager
    def _locked(self) -> Iterator[None]:
        with self._lock:
            if self._depth == 0:
                fd = os.open(self._dir / _LOCK_NAME, os.O_RDWR | os.O_CREAT, 0o600)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX)
                except BaseException:
                    os.close(fd)
                    raise
                self._fd = fd
            self._depth += 1
            try:
                yield
            finally:
                self._depth -= 1
                if self._depth == 0:
                    os.close(self._fd)

    def _image_path(self, snapshot_id: str) -> Path:
        return self._dir / f"{snapshot_id}{_IMAGE_SUFFIX}"

    def _sidecar_path(self, snapshot_id: str) -> Path:
        return self._dir / f"{snapshot_id}{_SIDECAR_SUFFIX}"

    def _check_id(self, snapshot_id: str) -> None:
        if not _ID.fullmatch(snapshot_id):
            raise SnapshotNotFoundError(f"no snapshot {snapshot_id!r}")

    def _new_id(self) -> str:
        while True:
            snapshot_id = secrets.token_hex(4)
            if not self._image_path(snapshot_id).exists() and (
                not self._sidecar_path(snapshot_id).exists()
            ):
                return snapshot_id

    def scan(self) -> Scan:
        """All complete snapshots, newest first, and the files that were skipped."""
        with self._locked():
            ids: set[str] = set()
            problems: list[ScanProblem] = []
            for entry in sorted(self._dir.iterdir()):
                if entry.name == _LOCK_NAME:
                    continue
                if entry.name.startswith(_TMP_PREFIX):
                    problems.append(ScanProblem(entry.name, "leftover temporary file"))
                elif entry.suffix in (_IMAGE_SUFFIX, _SIDECAR_SUFFIX) and _ID.fullmatch(entry.stem):
                    ids.add(entry.stem)
                else:
                    problems.append(ScanProblem(entry.name, "not a snapshot file"))
            snapshots: list[Snapshot] = []
            for snapshot_id in sorted(ids):
                if not self._image_path(snapshot_id).is_file():
                    problems.append(ScanProblem(snapshot_id, "sidecar without image"))
                    continue
                if not self._sidecar_path(snapshot_id).is_file():
                    problems.append(ScanProblem(snapshot_id, "image without sidecar"))
                    continue
                try:
                    snapshots.append(self._read_sidecar(snapshot_id))
                except SnapshotCorruptError as exc:
                    problems.append(ScanProblem(snapshot_id, str(exc)))
            snapshots.sort(key=_order, reverse=True)
            return Scan(tuple(snapshots), tuple(problems))

    def list(self) -> list[Snapshot]:
        result = self.scan()
        for problem in result.problems:
            log.warning("snapshot store: skipped %s: %s", problem.name, problem.reason)
        return list(result.snapshots)

    def _read_sidecar(self, snapshot_id: str) -> Snapshot:
        try:
            snapshot = Snapshot.from_json(json.loads(self._sidecar_path(snapshot_id).read_bytes()))
        except (OSError, KeyError, TypeError, ValueError, RecursionError) as exc:
            raise SnapshotCorruptError(f"bad sidecar: {exc}") from exc
        if snapshot.id != snapshot_id:
            raise SnapshotCorruptError(f"sidecar names snapshot {snapshot.id!r}")
        return snapshot

    def get(self, snapshot_id: str) -> Snapshot:
        self._check_id(snapshot_id)
        with self._locked():
            if not self._sidecar_path(snapshot_id).is_file():
                raise SnapshotNotFoundError(f"no snapshot {snapshot_id!r}")
            if not self._image_path(snapshot_id).is_file():
                raise SnapshotCorruptError("sidecar without image")
            return self._read_sidecar(snapshot_id)

    def export(self, snapshot_id: str) -> bytes:
        """The .oapimg bytes, checked against the image header and the sidecar."""
        with self._locked():
            snapshot = self.get(snapshot_id)
            blob = self._image_path(snapshot_id).read_bytes()
        try:
            image = ProgrammingImage.from_bytes(blob)
        except ImageFormatError as exc:
            raise SnapshotCorruptError(f"bad image: {exc}") from exc
        if image.sha256 != snapshot.sha256:
            raise SnapshotCorruptError("image does not match the sidecar")
        return blob

    def load(self, snapshot_id: str) -> ProgrammingImage:
        return ProgrammingImage.from_bytes(self.export(snapshot_id))

    def add(
        self,
        image: ProgrammingImage,
        kind: SnapshotKind = SnapshotKind.MANUAL,
        note: str = "",
        *,
        keep: Collection[str] = (),
    ) -> Snapshot:
        """Store a complete image. A partial image raises SnapshotIncompleteError.

        An automatic snapshot prunes the oldest ones above the limit, except the ids in `keep`.
        """
        _require_complete(image)
        with self._locked():
            snapshot = self._store(image, image.to_bytes(), SnapshotKind(kind), note)
            if snapshot.kind is SnapshotKind.AUTOMATIC:
                self._prune_automatic(keep={snapshot.id, *keep})
            return snapshot

    def import_image(self, blob: bytes, note: str = "") -> Snapshot:
        """Store a .oapimg file as a manual snapshot. A file that is not valid, not complete or
        not for firmware 6.8 and web version 1 raises SnapshotImportError."""
        if len(blob) > MAX_IMPORT_BYTES:
            raise SnapshotImportError(f"file of {len(blob)} bytes is above {MAX_IMPORT_BYTES}")
        try:
            image = ProgrammingImage.from_bytes(blob)
            _require_complete(image)
        except (ImageFormatError, SnapshotIncompleteError) as exc:
            raise SnapshotImportError(str(exc)) from exc
        if image.firmware not in SUPPORTED_FIRMWARE:
            raise SnapshotImportError(f"firmware {image.firmware!r} is not supported")
        if image.web_version not in SUPPORTED_WEB_VERSIONS:
            raise SnapshotImportError(f"web version {image.web_version} is not supported")
        with self._locked():
            return self._store(image, blob, SnapshotKind.MANUAL, note)

    def _store(
        self, image: ProgrammingImage, blob: bytes, kind: SnapshotKind, note: str
    ) -> Snapshot:
        newest = max((s.seq for s in self.scan().snapshots), default=0)
        snapshot = Snapshot(
            id=self._new_id(),
            created_at=self._clock(),
            kind=kind,
            note=note,
            sha256=image.sha256,
            firmware=image.firmware,
            hardware=image.hardware,
            web_version=image.web_version,
            seq=newest + 1,
        )
        sidecar = self._sidecar_bytes(snapshot)
        image_path = self._image_path(snapshot.id)
        _write_atomic(image_path, blob)
        try:
            _write_atomic(self._sidecar_path(snapshot.id), sidecar)
        except BaseException:
            image_path.unlink(missing_ok=True)
            raise
        return snapshot

    @staticmethod
    def _sidecar_bytes(snapshot: Snapshot) -> bytes:
        """Serialise the sidecar and read it back, so that a bad value fails before any write."""
        raw = json.dumps(snapshot.to_json(), sort_keys=True, indent=2).encode("utf-8")
        try:
            back = Snapshot.from_json(json.loads(raw))
        except (KeyError, TypeError, ValueError) as exc:
            raise SnapshotError(f"snapshot metadata is not valid: {exc}") from exc
        if back != snapshot:
            raise SnapshotError("snapshot metadata does not survive a round trip")
        return raw

    def set_note(self, snapshot_id: str, note: str) -> Snapshot:
        with self._locked():
            updated = replace(self.get(snapshot_id), note=note)
            _write_atomic(self._sidecar_path(snapshot_id), self._sidecar_bytes(updated))
            return updated

    def delete(self, snapshot_id: str) -> None:
        """Remove both files. A half snapshot reported by `scan` can be deleted by its id."""
        self._check_id(snapshot_id)
        with self._locked():
            paths = (self._sidecar_path(snapshot_id), self._image_path(snapshot_id))
            if not any(p.exists() for p in paths):
                raise SnapshotNotFoundError(f"no snapshot {snapshot_id!r}")
            for path in paths:
                path.unlink(missing_ok=True)
            _fsync_dir(self._dir)

    def _prune_automatic(self, keep: Collection[str]) -> None:
        automatic = [s for s in self.scan().snapshots if s.kind is SnapshotKind.AUTOMATIC]
        for snapshot in automatic[AUTOMATIC_KEEP:]:
            if snapshot.id in keep:
                continue
            with suppress(SnapshotNotFoundError):
                self.delete(snapshot.id)
