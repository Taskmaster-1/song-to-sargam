"""Read single members of a large remote zip with HTTP range requests, so whole datasets are never downloaded."""
import io, time, urllib.error, urllib.request, zipfile

class RemoteFile(io.RawIOBase):
    def __init__(self, url, block=1 << 20):
        self.url, self.pos, self.block, self.cache = url, 0, block, {}
        r = urllib.request.urlopen(urllib.request.Request(url, headers={"Range": "bytes=0-0"}), timeout=60)
        if r.status != 206:
            raise RuntimeError("server does not support range requests")
        self.size = int(r.headers["Content-Range"].split("/")[1])
    def seekable(self): return True
    def readable(self): return True
    def tell(self): return self.pos
    def seek(self, o, w=0):
        self.pos = o if w == 0 else self.pos + o if w == 1 else self.size + o
        return self.pos
    def _blk(self, i):
        if i not in self.cache:
            a = i * self.block; b = min(self.size, a + self.block) - 1
            q = urllib.request.Request(self.url, headers={"Range": f"bytes={a}-{b}"})
            if len(self.cache) > 24: self.cache.pop(next(iter(self.cache)))
            for wait in (5, 20, 60, None):      # the host sometimes answers 5xx; back off, then give up
                try:
                    self.cache[i] = urllib.request.urlopen(q, timeout=120).read(); break
                except urllib.error.HTTPError as e:
                    if e.code < 500 or wait is None: raise
                    time.sleep(wait)
        return self.cache[i]
    def readinto(self, buf):
        n = min(len(buf), self.size - self.pos)
        if n <= 0: return 0
        i, o = divmod(self.pos, self.block); d = self._blk(i)[o:o + n]
        buf[:len(d)] = d; self.pos += len(d); return len(d)

def open_zip(url): return zipfile.ZipFile(io.BufferedReader(RemoteFile(url), 1 << 16))
