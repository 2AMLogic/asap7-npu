"""The one copy of the archived OpenRCX SPEF unpack-and-hash code, shared by
the two flows that read a committed npu_top.spef.gz back: the SS SDF export
(postroute-sdf.sh, from its `python3 -I` heredoc) and STA replay and
extraction (sta-postroute.py).

Each caller keeps its own acceptance rule and names the lines it drops before
the normalized digest. The rules differ on purpose and are not unified here:

  SDF export   validates each gzip member header and trailer, drops every line
               starting `*DATE`, and requires at least one `without *DATE:`
               digest, all matching the normalized digest
  STA replay   uses Python's gzip reader, drops `*DATE ` and `*DATE` + tab,
               and also pins the raw first pass

Sharing the unpacking is what lets the exporter check the very file it hands
OpenROAD instead of inflating the archive twice.
"""
import gzip
import hashlib
import shutil
import zlib


def spef_digests(stream, date_prefixes):
    """(sha256 of STREAM, sha256 of its lines not starting with any of
    DATE_PREFIXES)."""
    raw, normalized = hashlib.sha256(), hashlib.sha256()
    for line in stream:
        raw.update(line)
        if not line.startswith(date_prefixes):
            normalized.update(line)
    return raw.hexdigest(), normalized.hexdigest()


def normalized_sha(path, date_prefixes):
    """The normalized one of spef_digests over the file PATH."""
    with open(path, "rb") as stream:
        return spef_digests(stream, date_prefixes)[1]


def _unpack_strict_gzip(source, dest):
    """Decode complete gzip members, validating each header (including FHCRC) and trailer."""
    blocks = iter(lambda: source.read(16 * 1024), b"")
    data = next(blocks, b"")
    while True:
        member = zlib.decompressobj(16 + zlib.MAX_WBITS)  # require a gzip wrapper
        while not member.eof:
            if not data:
                raise gzip.BadGzipFile("empty or truncated gzip archive")
            dest.write(member.decompress(data))
            data = member.unused_data or next(blocks, b"")
        if not data:
            return
        # GNU gunzip permits zero padding only after the last member.
        if data.startswith(b"\0"):
            if data.strip(b"\0") or any(block.strip(b"\0") for block in blocks):
                raise gzip.BadGzipFile("data after gzip padding")
            return


def unpack_spef(archive, target, date_prefixes, *, strict_gzip=False):
    """Unpack once and hash the resulting file. Export checks gzip headers as gunzip did."""
    with open(archive, "rb") as source, open(target, "w+b") as dest:
        if strict_gzip:
            _unpack_strict_gzip(source, dest)
        else:
            with gzip.open(source, "rb") as stream:
                shutil.copyfileobj(stream, dest)
        dest.seek(0)
        return spef_digests(dest, date_prefixes)
