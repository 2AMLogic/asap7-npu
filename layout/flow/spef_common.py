"""The one copy of the archived OpenRCX SPEF unpack-and-hash code, shared by
the two flows that read a committed npu_top.spef.gz back: the SS SDF export
(postroute-sdf.sh, from its `python3 -I` heredoc) and STA replay and
extraction (sta-postroute.py).

Each caller keeps its own acceptance rule and names the lines it drops before
the normalized digest. The rules differ on purpose and are not unified here:

  SDF export   drops every line starting `*DATE`, and accepts an archive whose
               set of `without *DATE:` digests is exactly its normalized digest
  STA replay   drops `*DATE ` and `*DATE` + tab, and also pins the raw first pass

Sharing the unpacking is what lets the exporter check the very file it hands
OpenROAD instead of inflating the archive twice.
"""
import gzip
import hashlib


def spef_digests(stream, date_prefixes, dest=None):
    """(sha256 of STREAM, sha256 of its lines not starting with any of
    DATE_PREFIXES), copying the bytes to DEST as they are read."""
    raw, normalized = hashlib.sha256(), hashlib.sha256()
    for line in stream:
        raw.update(line)
        if not line.startswith(date_prefixes):
            normalized.update(line)
        if dest is not None:
            dest.write(line)
    return raw.hexdigest(), normalized.hexdigest()


def normalized_sha(path, date_prefixes):
    """The normalized one of spef_digests over the file PATH."""
    with open(path, "rb") as stream:
        return spef_digests(stream, date_prefixes)[1]


def unpack_spef(archive, target, date_prefixes):
    """Decompress the gzip ARCHIVE into TARGET; spef_digests of the unpacked stream."""
    with gzip.open(archive, "rb") as stream, open(target, "wb") as dest:
        return spef_digests(stream, date_prefixes, dest)
