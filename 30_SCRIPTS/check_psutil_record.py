"""Check the vendored psutil wheel's RECORD against the bytes on disk (P15-F1, fix round 7).

Usage: python check_psutil_record.py <repo root>
Run it on a FRESH CLEAN CLONE: the bytes there are what git really stores. Every RECORD entry that
carries a hash must match its file's urlsafe-base64 SHA-256 (no padding) and byte size.
Exit 0 and "RECORD OK n files" when all match; exit 1 and one MISMATCH line per bad file otherwise.
"""
import base64
import csv
import hashlib
import os
import sys


def main(argv):
    if len(argv) != 2:
        print("usage: check_psutil_record.py <repo root>")
        return 2
    site = os.path.join(argv[1], "20_SRC")
    record = os.path.join(site, "psutil-7.2.2.dist-info", "RECORD")
    bad, checked = [], 0
    with open(record, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if len(row) < 3 or not row[1]:
                continue  # RECORD itself, and entries with no hash
            path, digest, size = row[0], row[1], row[2]
            algo, _, want = digest.partition("=")
            full = os.path.join(site, *path.split("/"))
            try:
                with open(full, "rb") as g:
                    data = g.read()
            except OSError as ex:
                bad.append("MISSING %s (%s)" % (path, type(ex).__name__))
                continue
            got = base64.urlsafe_b64encode(hashlib.new(algo, data).digest()).rstrip(b"=").decode("ascii")
            checked += 1
            if got != want or str(len(data)) != size:
                bad.append("MISMATCH %s: RECORD %s %s, file %s %d" % (path, want, size, got, len(data)))
    for line in bad:
        print(line)
    if bad:
        print("RECORD FAILED %d of %d" % (len(bad), checked))
        return 1
    print("RECORD OK %d files" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
