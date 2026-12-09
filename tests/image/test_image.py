import hashlib
from datetime import UTC, datetime

import pytest

from open_amica_prog.image.image import ImageFormatError, ProgrammingImage
from open_amica_prog.image.segments import IMAGE_SIZE


def make_image(data: bytes | None = None) -> ProgrammingImage:
    return ProgrammingImage(
        data=data if data is not None else bytes(i % 251 for i in range(IMAGE_SIZE)),
        read_at=datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC),
        duration_s=12.5,
        firmware="6.8",
        hardware="2.0",
        web_version=1,
        sections=("zones", "codes"),
        ranges=((402, 5679), (7103, 1993)),
    )


def test_round_trip(tmp_path):
    img = make_image()
    path = tmp_path / "a.oapimg"
    img.save(path)
    assert ProgrammingImage.load(path) == img
    assert img.sha256 == hashlib.sha256(img.data).hexdigest()


def test_sha_mismatch(tmp_path):
    blob = bytearray(make_image().to_bytes())
    blob[-1] ^= 0xFF
    path = tmp_path / "a.oapimg"
    path.write_bytes(bytes(blob))
    with pytest.raises(ImageFormatError, match="SHA-256"):
        ProgrammingImage.load(path)


def test_truncated_data():
    blob = make_image().to_bytes()[:-10]
    with pytest.raises(ImageFormatError, match="length"):
        ProgrammingImage.from_bytes(blob)


@pytest.mark.parametrize("blob", [b"", b"nope" * 10, b"OAPIMG1\n\x00\x00\x00\x05{}"])
def test_bad_container(blob):
    with pytest.raises(ImageFormatError):
        ProgrammingImage.from_bytes(blob)


def test_wrong_image_size():
    with pytest.raises(ImageFormatError):
        make_image(b"\x00" * 10)


def _without_warning(blob: bytes) -> bytes:
    import json

    from open_amica_prog.image.image import MAGIC

    start = len(MAGIC) + 4
    size = int.from_bytes(blob[len(MAGIC) : start], "big")
    header = json.loads(blob[start : start + size])
    del header["warning"]
    raw = json.dumps(header, sort_keys=True).encode("ascii")
    return MAGIC + len(raw).to_bytes(4, "big") + raw + blob[start + size :]


def test_header_warns_that_the_file_holds_codes_and_old_files_still_load():
    import json

    from open_amica_prog.image.image import CODES_WARNING, MAGIC

    img = make_image()
    blob = img.to_bytes()
    start = len(MAGIC) + 4
    header = json.loads(blob[start : start + int.from_bytes(blob[len(MAGIC) : start], "big")])
    assert header["warning"] == CODES_WARNING
    assert "access codes" in CODES_WARNING
    assert ProgrammingImage.from_bytes(_without_warning(blob)) == img
