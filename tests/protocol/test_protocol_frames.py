import pytest

from open_amica_prog.protocol import frames
from open_amica_prog.protocol.errors import ChecksumError


def test_request_vectors():
    assert frames.version_request().hex() == "03010507"
    assert frames.identify_request().hex() == "800282"
    assert frames.programming_header_request(0x05).hex() == "800585"
    assert frames.programming_header_request(0x07).hex() == "800787"
    assert frames.end_programming_request().hex() == "100102000013"
    assert frames.read_request(0x0192, 238).hex() == "30920100ee4d"
    assert frames.write_request(0x0FFA, b"\x01\x02\x03").hex() == "10fa0f0003010203e6"
    assert frames.code_request(frames.OP_REMOTE_CODE, "111111").hex() == "020631313131313104"
    assert frames.code_request(frames.OP_TECHNICIAN_CODE, "000000").hex() == "010630303030303007"


def test_code_rejects_non_ascii_and_bad_length():
    for code in ("", "é", "1" * 17):
        with pytest.raises(ValueError, match="panel code"):
            frames.code_request(frames.OP_REMOTE_CODE, code)


def test_unseal():
    assert frames.unseal(bytes([0x06])) == bytes([0x06])
    assert frames.unseal(bytes([1, 2, 3])) == bytes([1, 2])
    with pytest.raises(ChecksumError):
        frames.unseal(bytes([1, 2, 4]))


@pytest.mark.parametrize(
    ("web_version", "firmware_id", "expected"),
    [(1, 68, 0x07), (1, 28, 0x07), (1, 27, 0x05), (0, 68, 0x05), (0, 21, 0x05)],
)
def test_programming_subcommand(web_version, firmware_id, expected):
    assert frames.programming_subcommand(web_version, firmware_id) == expected


def test_split_read():
    assert frames.split_read(0x192, 238) == [(0x192, 238)]
    assert frames.split_read(0x192, 239) == [(0x192, 238), (0x192 + 238, 1)]
    assert frames.split_read(0, 0) == []


def test_split_write_respects_block_size():
    blocks = frames.split_write(0x0100, 700)
    assert blocks == [(0x100, 230), (0x100 + 230, 230), (0x100 + 460, 230), (0x100 + 690, 10)]


def test_split_write_never_crosses_a_page():
    assert frames.split_write(4090, 20) == [(4090, 6), (4096, 14)]
    assert frames.split_write(4096 - 230, 230) == [(4096 - 230, 230)]
    assert frames.split_write(4096 - 229, 230) == [(4096 - 229, 229), (4096, 1)]
    assert frames.split_write(4096, 230) == [(4096, 230)]


def test_split_write_covers_the_range_exactly():
    for address, length in [(0, 20000), (4095, 1), (4095, 2), (0x0192, 9000), (8190, 4400)]:
        blocks = frames.split_write(address, length)
        assert blocks[0][0] == address
        assert sum(size for _, size in blocks) == length
        for (start, size), (next_start, _) in zip(blocks, blocks[1:], strict=False):
            assert start + size == next_start
        for start, size in blocks:
            assert 0 < size <= frames.MAX_WRITE_BLOCK
            assert start // frames.PAGE_SIZE == (start + size - 1) // frames.PAGE_SIZE
