"""Pin every date inside an ISO 9660 image to one moment.

genisoimage stamps the volume descriptors with the time it ran and writes
the Rock Ridge "attributes changed" time (the file's ctime, which cannot be
set) into each TF entry. Both change from one run to the next, so two
builds of the same tree differ by a few bytes. This module walks the image
after genisoimage has written it and sets all of those dates to one fixed
time, which makes the build repeatable byte for byte.

It touches only date fields: the volume descriptors' creation, modification
and effective dates, the recording date of every directory record (in the
ISO 9660 tree and in the Joliet tree), and every timestamp in a Rock Ridge
TF entry. Nothing else in the image moves.
"""

from __future__ import annotations

import mmap
import struct
import time

SECTOR = 2048


def _long_date(epoch: int) -> bytes:
    """17-byte volume descriptor date, UTC."""
    t = time.gmtime(epoch)
    return time.strftime("%Y%m%d%H%M%S", t).encode("ascii") + b"00" + b"\x00"


def _short_date(epoch: int) -> bytes:
    """7-byte directory record date, UTC."""
    t = time.gmtime(epoch)
    return bytes(
        [t.tm_year - 1900, t.tm_mon, t.tm_mday, t.tm_hour, t.tm_min, t.tm_sec, 0]
    )


def _patch_susp(
    buf: bytearray, start: int, end: int, epoch: int, pending: list
) -> None:
    """Patch TF entries in a System Use area; queue CE continuation areas."""
    pos = start
    while pos + 4 <= end:
        sig = bytes(buf[pos : pos + 2])
        length = buf[pos + 2]
        if length < 4 or pos + length > end:
            break
        if sig == b"TF":
            flags = buf[pos + 4]
            size = 17 if flags & 0x80 else 7
            stamp = _long_date(epoch) if size == 17 else _short_date(epoch)
            count = bin(flags & 0x7F).count("1")
            p = pos + 5
            for _ in range(count):
                if p + size > pos + length:
                    break
                buf[p : p + size] = stamp
                p += size
        elif sig == b"CE":
            block = struct.unpack_from("<I", buf, pos + 4)[0]
            offset = struct.unpack_from("<I", buf, pos + 12)[0]
            ce_len = struct.unpack_from("<I", buf, pos + 20)[0]
            pending.append(block * SECTOR + offset)
            pending.append(ce_len)
        elif sig == b"ST":
            break
        pos += length


def _walk_tree(buf: bytearray, root_offset: int, epoch: int, rock_ridge: bool) -> None:
    stack = [root_offset]
    seen: set[int] = set()
    short = _short_date(epoch)
    while stack:
        rec = stack.pop()
        extent = struct.unpack_from("<I", buf, rec + 2)[0]
        size = struct.unpack_from("<I", buf, rec + 10)[0]
        if extent in seen:
            continue
        seen.add(extent)
        pos = extent * SECTOR
        end = pos + size
        while pos < end:
            length = buf[pos]
            if length == 0:
                pos = (pos // SECTOR + 1) * SECTOR
                continue
            buf[pos + 18 : pos + 25] = short
            flags = buf[pos + 25]
            name_len = buf[pos + 32]
            name = bytes(buf[pos + 33 : pos + 33 + name_len])
            if rock_ridge:
                su_start = pos + 33 + name_len + (0 if name_len % 2 else 1)
                pending: list = []
                _patch_susp(buf, su_start, pos + length, epoch, pending)
                while pending:
                    ce_off, ce_len = pending.pop(0), pending.pop(0)
                    _patch_susp(buf, ce_off, ce_off + ce_len, epoch, pending)
            if flags & 0x02 and name not in (b"\x00", b"\x01"):
                stack.append(pos)
            pos += length


def pin_dates(path: str, epoch: int) -> None:
    """Rewrite every date field in the ISO at ``path`` to ``epoch`` (UTC)."""
    with open(path, "r+b") as fh, mmap.mmap(fh.fileno(), 0) as buf:
        _pin(buf, epoch)


def _pin(buf, epoch: int) -> None:
    long_date = _long_date(epoch)
    sector = 16
    while True:
        base = sector * SECTOR
        vd_type = buf[base]
        if buf[base + 1 : base + 6] != b"CD001":
            raise ValueError("not an ISO 9660 image")
        if vd_type == 255:
            break
        if vd_type in (1, 2):
            buf[base + 813 : base + 830] = long_date  # creation
            buf[base + 830 : base + 847] = long_date  # modification
            buf[base + 864 : base + 881] = long_date  # effective
            # Rock Ridge lives in the primary tree only; Joliet has none.
            _walk_tree(buf, base + 156, epoch, rock_ridge=(vd_type == 1))
            buf[base + 156 + 18 : base + 156 + 25] = _short_date(epoch)
        sector += 1
