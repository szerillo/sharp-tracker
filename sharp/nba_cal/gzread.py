"""Tolerant reader for multi-member gzip files with corrupt stretches: stream-decompress in 1 MB chunks; keep every line decoded
before a break; on a break, jump to the next gzip header (1f 8b 08) and carry on. Partial lines at a break fail the json parse."""
import zlib


def lines(path, stats=None):
    data = open(path, 'rb').read(); pos, n, bad = 0, len(data), 0
    while pos < n:
        d = zlib.decompressobj(16 + zlib.MAX_WBITS); tail = b''; p = pos; ok = False
        try:
            while p < n:
                chunk = data[p:p + (1 << 20)]
                out = d.decompress(chunk)
                buf = tail + out; parts = buf.split(b'\n'); tail = parts.pop()
                for l in parts:
                    if l: yield l.decode('utf-8', 'replace')
                if d.eof:
                    p += len(chunk) - len(d.unused_data); ok = True; break
                p += len(chunk)
        except zlib.error:
            pass
        if tail and ok: yield tail.decode('utf-8', 'replace')
        if ok: pos = p; continue
        if p >= n and not ok and not d.eof:
            if tail: yield tail.decode('utf-8', 'replace')
            break
        bad += 1
        nxt = data.find(b'\x1f\x8b\x08', max(p, pos + 1))
        if nxt < 0: break
        pos = nxt
    if stats is not None: stats['bad_members'] = bad
