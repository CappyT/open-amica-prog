import fcntl
import json
import os
import random
import threading
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from open_amica_prog import snapshots as snapshots_module
from open_amica_prog.image.image import MAGIC, MAX_HEADER_BYTES, ProgrammingImage
from open_amica_prog.image.segments import IMAGE_SIZE, SECTIONS
from open_amica_prog.snapshots import (
    AUTOMATIC_KEEP,
    MAX_IMPORT_BYTES,
    SnapshotCorruptError,
    SnapshotError,
    SnapshotImportError,
    SnapshotIncompleteError,
    SnapshotKind,
    SnapshotNotFoundError,
    SnapshotStore,
)

START = datetime(2026, 1, 1, tzinfo=UTC)


def make_image(seed: int = 0) -> ProgrammingImage:
    return ProgrammingImage(
        data=bytes((i + seed) % 251 for i in range(IMAGE_SIZE)),
        read_at=datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
        duration_s=12.5,
        firmware="6.8",
        hardware="2.0",
        web_version=1,
        sections=tuple(section.key for section in SECTIONS),
        ranges=((0, IMAGE_SIZE),),
    )


class Clock:
    def __init__(self) -> None:
        self.now = START

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


@pytest.fixture
def store(tmp_path):
    return SnapshotStore(tmp_path / "snapshots", clock=Clock())


def files(store: SnapshotStore) -> list[str]:
    return sorted(p.name for p in store._dir.iterdir() if p.name != ".lock")


def test_creates_directory(tmp_path):
    SnapshotStore(tmp_path / "a" / "b")
    assert (tmp_path / "a" / "b").is_dir()


def test_add_stores_image_and_sidecar(store):
    image = make_image()
    snap = store.add(image, SnapshotKind.MANUAL, "before the winter")
    assert len(snap.id) == 8
    assert int(snap.id, 16) >= 0
    assert snap.kind is SnapshotKind.MANUAL
    assert snap.note == "before the winter"
    assert snap.sha256 == image.sha256
    assert (snap.firmware, snap.hardware, snap.web_version) == ("6.8", "2.0", 1)
    assert snap.created_at.tzinfo is not None
    assert files(store) == [f"{snap.id}.json", f"{snap.id}.oapimg"]
    assert store.get(snap.id) == snap
    assert store.load(snap.id) == image
    assert store.export(snap.id) == image.to_bytes()


def test_sidecar_is_plain_json(store):
    snap = store.add(make_image(), SnapshotKind.AUTOMATIC, "n")
    raw = json.loads((store._dir / f"{snap.id}.json").read_text())
    assert raw["id"] == snap.id
    assert raw["kind"] == "automatic"
    assert raw["sha256"] == snap.sha256
    assert raw["created_at"].endswith("+00:00")


def test_default_kind_is_manual(store):
    assert store.add(make_image()).kind is SnapshotKind.MANUAL


def test_ids_are_unique(store):
    ids = {store.add(make_image(), SnapshotKind.MANUAL).id for _ in range(300)}
    assert len(ids) == 300


def test_id_collision_is_retried(store, monkeypatch):
    first = store.add(make_image())
    ids = iter([first.id, "0badc0de"])
    seen = []

    def fake_token_hex(n):
        value = next(ids, None)
        seen.append(value)
        return value or "00000000"

    monkeypatch.setattr(snapshots_module.secrets, "token_hex", fake_token_hex)
    second = store._new_id()
    assert second == "0badc0de"
    assert seen == [first.id, "0badc0de"]


def test_list_newest_first(store):
    ids = [store.add(make_image(i), SnapshotKind.MANUAL).id for i in range(4)]
    assert [s.id for s in store.list()] == ids[::-1]


def test_list_empty(store):
    assert store.list() == []


def test_retention_keeps_newest_automatic_and_all_manual(store):
    manual = [store.add(make_image(i), SnapshotKind.MANUAL, f"m{i}") for i in range(3)]
    automatic = [
        store.add(make_image(i), SnapshotKind.AUTOMATIC) for i in range(AUTOMATIC_KEEP + 5)
    ]
    manual.append(store.add(make_image(9), SnapshotKind.MANUAL, "late"))
    listed = store.list()
    kept_auto = [s.id for s in listed if s.kind is SnapshotKind.AUTOMATIC]
    assert kept_auto == [s.id for s in automatic[5:]][::-1]
    assert {s.id for s in listed if s.kind is SnapshotKind.MANUAL} == {s.id for s in manual}
    for dropped in automatic[:5]:
        with pytest.raises(SnapshotNotFoundError):
            store.get(dropped.id)
        assert not (store._dir / f"{dropped.id}.oapimg").exists()
        assert not (store._dir / f"{dropped.id}.json").exists()


def test_retention_runs_only_after_an_automatic_add(store):
    for i in range(AUTOMATIC_KEEP):
        store.add(make_image(i), SnapshotKind.AUTOMATIC)
    store.add(make_image(), SnapshotKind.MANUAL)
    assert len(store.list()) == AUTOMATIC_KEEP + 1
    store.add(make_image(), SnapshotKind.AUTOMATIC)
    assert len(store.list()) == AUTOMATIC_KEEP + 1


def test_retention_never_deletes_an_old_manual_snapshot(store):
    old_manual = store.add(make_image(), SnapshotKind.MANUAL)
    for i in range(AUTOMATIC_KEEP * 2):
        store.add(make_image(i), SnapshotKind.AUTOMATIC)
    assert store.get(old_manual.id) == old_manual


def test_failed_sidecar_write_leaves_nothing(store, monkeypatch):
    real = snapshots_module._write_atomic
    calls = []

    def flaky(path, data):
        calls.append(path.name)
        if path.suffix == ".json":
            raise OSError("disk full")
        real(path, data)

    monkeypatch.setattr(snapshots_module, "_write_atomic", flaky)
    with pytest.raises(OSError, match="disk full"):
        store.add(make_image())
    assert len(calls) == 2
    assert files(store) == []
    assert store.list() == []


def test_failed_rename_leaves_no_partial_file(store, monkeypatch):
    def broken_replace(self, target):
        raise OSError("rename failed")

    monkeypatch.setattr(type(store._dir), "replace", broken_replace)
    with pytest.raises(OSError, match="rename failed"):
        store.add(make_image())
    assert files(store) == []


def test_crash_between_image_and_sidecar_is_skipped_and_reported(store):
    good = store.add(make_image(1))
    orphan = store.add(make_image(2))
    (store._dir / f"{orphan.id}.json").unlink()
    scan = store.scan()
    assert [s.id for s in scan.snapshots] == [good.id]
    assert [(p.name, p.reason) for p in scan.problems] == [(orphan.id, "image without sidecar")]
    assert [s.id for s in store.list()] == [good.id]
    store.delete(orphan.id)
    assert files(store) == sorted([f"{good.id}.json", f"{good.id}.oapimg"])


def test_sidecar_without_image_is_skipped_and_reported(store):
    good = store.add(make_image(1))
    orphan = store.add(make_image(2))
    (store._dir / f"{orphan.id}.oapimg").unlink()
    scan = store.scan()
    assert [s.id for s in scan.snapshots] == [good.id]
    assert [(p.name, p.reason) for p in scan.problems] == [(orphan.id, "sidecar without image")]
    with pytest.raises(SnapshotCorruptError):
        store.get(orphan.id)
    store.delete(orphan.id)
    assert [p.name for p in store.scan().problems] == []


@pytest.mark.parametrize(
    "content",
    [b"", b"{", b"[]", b'{"format": 2}', b'{"format": 1}', b"\xff\xfe"],
)
def test_bad_sidecar_is_skipped_and_reported(store, content):
    good = store.add(make_image(1))
    bad = store.add(make_image(2))
    (store._dir / f"{bad.id}.json").write_bytes(content)
    scan = store.scan()
    assert [s.id for s in scan.snapshots] == [good.id]
    assert [p.name for p in scan.problems] == [bad.id]
    assert [s.id for s in store.list()] == [good.id]


def test_sidecar_naming_another_id_is_reported(store):
    a = store.add(make_image(1))
    b = store.add(make_image(2))
    (store._dir / f"{b.id}.json").write_bytes((store._dir / f"{a.id}.json").read_bytes())
    scan = store.scan()
    assert [s.id for s in scan.snapshots] == [a.id]
    assert [p.name for p in scan.problems] == [b.id]


def test_stray_and_temporary_files_are_reported_not_listed(store):
    good = store.add(make_image())
    (store._dir / ".tmp-1234abcd-0123abcd.oapimg").write_bytes(b"half")
    (store._dir / "notes.txt").write_text("x")
    scan = store.scan()
    assert [s.id for s in scan.snapshots] == [good.id]
    assert {p.name for p in scan.problems} == {".tmp-1234abcd-0123abcd.oapimg", "notes.txt"}


def test_truncated_image_file_fails_on_export(store):
    snap = store.add(make_image())
    path = store._dir / f"{snap.id}.oapimg"
    path.write_bytes(path.read_bytes()[:-100])
    with pytest.raises(SnapshotCorruptError):
        store.export(snap.id)
    with pytest.raises(SnapshotCorruptError):
        store.load(snap.id)


def test_image_that_does_not_match_the_sidecar_fails_on_export(store):
    a = store.add(make_image(1))
    b = store.add(make_image(2))
    (store._dir / f"{b.id}.oapimg").write_bytes((store._dir / f"{a.id}.oapimg").read_bytes())
    with pytest.raises(SnapshotCorruptError, match="sidecar"):
        store.export(b.id)


def test_import_stores_manual_snapshot_with_the_same_bytes(store):
    blob = make_image(3).to_bytes()
    snap = store.import_image(blob, "from my laptop")
    assert snap.kind is SnapshotKind.MANUAL
    assert snap.note == "from my laptop"
    assert snap.sha256 == make_image(3).sha256
    assert store.export(snap.id) == blob


def test_import_is_manual_and_not_pruned(store):
    imported = store.import_image(make_image().to_bytes())
    for i in range(AUTOMATIC_KEEP + 3):
        store.add(make_image(i), SnapshotKind.AUTOMATIC)
    assert store.get(imported.id).kind is SnapshotKind.MANUAL


def _flipped(blob: bytes, position: int) -> bytes:
    raw = bytearray(blob)
    raw[position] ^= 0xFF
    return bytes(raw)


BLOB = make_image().to_bytes()


@pytest.mark.parametrize(
    "blob",
    [
        pytest.param(b"", id="empty"),
        pytest.param(b"not an image" * 50, id="garbage"),
        pytest.param(BLOB[:8], id="magic-only"),
        pytest.param(BLOB[:40], id="truncated-header"),
        pytest.param(BLOB[:-1], id="truncated-data"),
        pytest.param(BLOB[: len(BLOB) // 2], id="half"),
        pytest.param(BLOB + b"x", id="trailing-byte"),
        pytest.param(_flipped(BLOB, len(BLOB) - 1), id="data-corrupt"),
        pytest.param(_flipped(BLOB, 0), id="magic-corrupt"),
        pytest.param(_flipped(BLOB, 20), id="header-corrupt"),
    ],
)
def test_import_refuses_a_bad_file(store, blob):
    with pytest.raises(SnapshotImportError):
        store.import_image(blob)
    assert files(store) == []


def test_set_note_persists_and_keeps_the_other_fields(store, tmp_path):
    snap = store.add(make_image(), SnapshotKind.AUTOMATIC, "old")
    updated = store.set_note(snap.id, "new note")
    assert updated.note == "new note"
    assert updated.id == snap.id
    assert updated.created_at == snap.created_at
    assert updated.kind is SnapshotKind.AUTOMATIC
    assert updated.sha256 == snap.sha256
    reopened = SnapshotStore(store._dir)
    assert reopened.get(snap.id) == updated
    assert reopened.load(snap.id) == make_image()
    assert store.set_note(snap.id, "").note == ""


def test_set_note_on_unknown_id(store):
    with pytest.raises(SnapshotNotFoundError):
        store.set_note("deadbeef", "x")


def test_set_note_does_not_change_the_order(store):
    first = store.add(make_image(1))
    second = store.add(make_image(2))
    store.set_note(first.id, "edited")
    assert [s.id for s in store.list()] == [second.id, first.id]


def test_delete_removes_both_files(store):
    keep = store.add(make_image(1))
    gone = store.add(make_image(2))
    store.delete(gone.id)
    assert files(store) == sorted([f"{keep.id}.json", f"{keep.id}.oapimg"])
    with pytest.raises(SnapshotNotFoundError):
        store.get(gone.id)
    with pytest.raises(SnapshotNotFoundError):
        store.delete(gone.id)


@pytest.mark.parametrize(
    "bad", ["", "..", "../x", "a/b", "DEADBEEF", "deadbee", "deadbeef0", "x" * 8]
)
def test_ids_outside_the_format_are_not_found(store, bad):
    for call in (store.get, store.export, store.load, store.delete):
        with pytest.raises(SnapshotNotFoundError):
            call(bad)


def test_unknown_id(store):
    for call in (store.get, store.export, store.load, store.delete):
        with pytest.raises(SnapshotNotFoundError):
            call("deadbeef")


def test_every_write_syncs_the_file_before_the_rename(store, monkeypatch):
    events = []
    real_fsync, real_replace = os.fsync, Path.replace

    def fsync(fd):
        events.append("fsync")
        real_fsync(fd)

    def replace(self, target):
        events.append("replace")
        return real_replace(self, target)

    monkeypatch.setattr(snapshots_module.os, "fsync", fsync)
    monkeypatch.setattr(Path, "replace", replace)
    store.add(make_image())
    assert events.count("replace") == 2
    for i, event in enumerate(events):
        if event == "replace":
            assert events[i - 1] == "fsync"
    assert events[-1] == "fsync"


# --- retention order ------------------------------------------------------------------------


def test_clock_step_back_keeps_the_automatic_backup_just_taken(tmp_path):
    clock = Clock()
    store = SnapshotStore(tmp_path, clock=clock)
    for i in range(AUTOMATIC_KEEP):
        store.add(make_image(i), SnapshotKind.AUTOMATIC)
    clock.now = datetime(2020, 1, 1, tzinfo=UTC)
    backup = store.add(make_image(99), SnapshotKind.AUTOMATIC, "before write")
    assert store.load(backup.id) == make_image(99)
    listed = store.list()
    assert listed[0].id == backup.id
    assert len(listed) == AUTOMATIC_KEEP


def test_equal_timestamps_keep_the_automatic_backup_just_taken(tmp_path, monkeypatch):
    counter = iter(range(0xFFFFFFFF, 0, -1))
    monkeypatch.setattr(snapshots_module.secrets, "token_hex", lambda _n: f"{next(counter):08x}")
    fixed = datetime(2026, 6, 1, tzinfo=UTC)
    store = SnapshotStore(tmp_path, clock=lambda: fixed)
    for i in range(AUTOMATIC_KEEP):
        store.add(make_image(i), SnapshotKind.AUTOMATIC)
    backup = store.add(make_image(99), SnapshotKind.AUTOMATIC)
    assert backup.id in {s.id for s in store.list()}


def test_retention_follows_insertion_order_with_a_jumping_clock(tmp_path):
    rng = random.Random(3)
    clock = Clock()
    store = SnapshotStore(tmp_path, clock=clock)
    added = []
    for i in range(AUTOMATIC_KEEP + 20):
        clock.now = START + timedelta(seconds=rng.randrange(10_000))
        added.append(store.add(make_image(i), SnapshotKind.AUTOMATIC).id)
    assert [s.id for s in store.list()] == added[20:][::-1]


def _drop_seq(store: SnapshotStore, snapshot_id: str) -> None:
    path = store._dir / f"{snapshot_id}.json"
    raw = json.loads(path.read_text())
    del raw["seq"]
    path.write_text(json.dumps(raw))


def test_sidecar_without_seq_sorts_before_numbered_ones_and_is_pruned_first(store):
    legacy = [store.add(make_image(i), SnapshotKind.AUTOMATIC) for i in range(2)]
    for snap in legacy:
        _drop_seq(store, snap.id)
    assert store.get(legacy[0].id).seq == 0
    manual = store.add(make_image(7), SnapshotKind.MANUAL)
    assert [s.id for s in store.list()] == [manual.id, legacy[1].id, legacy[0].id]
    numbered = [store.add(make_image(i), SnapshotKind.AUTOMATIC).id for i in range(AUTOMATIC_KEEP)]
    kept = [s.id for s in store.list() if s.kind is SnapshotKind.AUTOMATIC]
    assert kept == numbered[::-1]
    assert store.get(manual.id) == manual


def test_seq_grows_by_one_per_snapshot(store):
    seqs = [store.add(make_image(i)).seq for i in range(3)]
    assert seqs == [1, 2, 3]


def test_prune_tolerates_a_snapshot_removed_by_another_instance(tmp_path):
    first = SnapshotStore(tmp_path, clock=Clock())
    for i in range(AUTOMATIC_KEEP):
        first.add(make_image(i), SnapshotKind.AUTOMATIC)
    second = SnapshotStore(tmp_path, clock=first._clock)
    real_scan = second.scan

    def scan_then_other_prunes():
        result = real_scan()
        if len(result.snapshots) > AUTOMATIC_KEEP:
            victim = result.snapshots[-1].id
            (tmp_path / f"{victim}.json").unlink()
            (tmp_path / f"{victim}.oapimg").unlink()
        return result

    second.scan = scan_then_other_prunes
    backup = second.add(make_image(99), SnapshotKind.AUTOMATIC)
    assert second.get(backup.id) == backup
    assert len(first.list()) == AUTOMATIC_KEEP


# --- lock -----------------------------------------------------------------------------------


def _try_lock(directory: Path) -> bool:
    fd = os.open(directory / ".lock", os.O_RDWR | os.O_CREAT)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    finally:
        os.close(fd)
    return True


def test_operations_hold_a_flock_other_instances_cannot_take(tmp_path):
    store = SnapshotStore(tmp_path)
    assert _try_lock(tmp_path)
    with store._locked():
        assert not _try_lock(tmp_path)
        with store._locked():
            assert not _try_lock(tmp_path)
        assert not _try_lock(tmp_path)
    assert _try_lock(tmp_path)


def test_lock_is_released_after_an_error(tmp_path):
    store = SnapshotStore(tmp_path)
    with pytest.raises(SnapshotNotFoundError):
        store.delete("deadbeef")
    assert _try_lock(tmp_path)


def test_two_stores_adding_in_threads_keep_the_limit(tmp_path):
    stores = [SnapshotStore(tmp_path), SnapshotStore(tmp_path)]
    errors = []

    def work(store, base):
        try:
            for i in range(15):
                store.add(make_image(base + i), SnapshotKind.AUTOMATIC)
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(stores[n % 2], n * 100)) for n in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []
    result = stores[0].scan()
    assert result.problems == ()
    assert len(result.snapshots) == AUTOMATIC_KEEP
    assert sorted(s.seq for s in result.snapshots) == list(range(11, 61))


# --- complete, supported and well-formed images ----------------------------------------------


def _partial(ranges):
    image = make_image()
    return ProgrammingImage(
        data=image.data,
        read_at=image.read_at,
        duration_s=image.duration_s,
        firmware=image.firmware,
        hardware=image.hardware,
        web_version=image.web_version,
        sections=image.sections,
        ranges=ranges,
    )


@pytest.mark.parametrize(
    "ranges",
    [
        (),
        ((402, 5679),),
        ((0, IMAGE_SIZE - 1),),
        ((1, IMAGE_SIZE - 1),),
        ((0, 1000), (1001, IMAGE_SIZE - 1001)),
    ],
)
def test_partial_image_is_refused(store, ranges):
    image = _partial(ranges)
    with pytest.raises(SnapshotIncompleteError):
        store.add(image, SnapshotKind.AUTOMATIC)
    with pytest.raises(SnapshotImportError):
        store.import_image(image.to_bytes())
    assert files(store) == []


def test_image_read_in_several_ranges_that_cover_everything_is_stored(store):
    image = _partial(((5000, IMAGE_SIZE - 5000), (0, 3000), (2000, 3500)))
    assert store.load(store.add(image).id) == image


def _blob_with(**fields) -> bytes:
    image = make_image()
    blob = image.to_bytes()
    start = len(MAGIC) + 4
    length = int.from_bytes(blob[len(MAGIC) : start], "big")
    header = json.loads(blob[start : start + length])
    header.update(fields)
    raw = json.dumps(header).encode()
    return MAGIC + len(raw).to_bytes(4, "big") + raw + image.data


@pytest.mark.parametrize(
    "fields",
    [
        {"firmware": 68},
        {"firmware": None},
        {"hardware": ["2.0"]},
        {"web_version": "1"},
        {"web_version": 1.0},
        {"web_version": True},
        {"duration_s": "12"},
        {"duration_s": True},
        {"read_at": 5},
        {"sections": [1]},
        {"sections": "zones"},
        {"ranges": [[0]]},
        {"ranges": [["0", 1]]},
        {"ranges": [[0, 1.5]]},
        {"ranges": 5},
    ],
)
def test_import_refuses_a_header_with_the_wrong_types(store, fields):
    with pytest.raises(SnapshotImportError):
        store.import_image(_blob_with(**fields))
    assert files(store) == []


@pytest.mark.parametrize(
    "fields", [{"firmware": "7.0"}, {"firmware": ""}, {"web_version": 2}, {"web_version": 0}]
)
def test_import_refuses_an_unsupported_layout(store, fields):
    with pytest.raises(SnapshotImportError, match="not supported"):
        store.import_image(_blob_with(**fields))


def test_import_with_odd_but_valid_strings_survives_a_listing(store):
    snap = store.import_image(_blob_with(hardware="h\u00e9 \ud800"), "note \u00e9 \ud800")
    assert [s.id for s in store.list()] == [snap.id]
    assert store.get(snap.id).note == "note \u00e9 \ud800"


def test_import_with_a_deeply_nested_header_raises_import_error(store):
    header = b"[" * (MAX_HEADER_BYTES - 1)
    blob = MAGIC + len(header).to_bytes(4, "big") + header
    with pytest.raises(SnapshotImportError):
        store.import_image(blob)


def test_import_with_an_oversized_header_is_refused(store):
    header = b"[" * (MAX_HEADER_BYTES + 1)
    with pytest.raises(SnapshotImportError, match="header length"):
        store.import_image(MAGIC + len(header).to_bytes(4, "big") + header)


def test_import_with_a_huge_declared_header_length_is_refused(store):
    with pytest.raises(SnapshotImportError):
        store.import_image(MAGIC + b"\xff\xff\xff\xff" + b"{}")


def test_import_above_the_size_cap_is_refused(store):
    with pytest.raises(SnapshotImportError, match="above"):
        store.import_image(make_image().to_bytes() + bytes(MAX_IMPORT_BYTES))


def test_bad_metadata_fails_before_any_write(store):
    with pytest.raises(SnapshotError):
        store.add(make_image(), SnapshotKind.MANUAL, note=5)
    assert files(store) == []
