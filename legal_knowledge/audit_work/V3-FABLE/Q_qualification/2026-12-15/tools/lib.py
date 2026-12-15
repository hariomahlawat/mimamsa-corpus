"""Read-only access to a kbuild content-addressed cache (trees/index/cas). Every object read is re-hashed."""
import hashlib, json
from pathlib import Path
class Cache:
    def __init__(self, root, repo="hariomahlawat/mimamsa-corpus", rev="2a9eeef413b85f845af8b34748a2db59d4754906"):
        self.root, self.rev = Path(root), rev
        key = repo.replace("/", "--")
        self.index = json.loads((self.root / "index" / key / f"{rev}.json").read_text(encoding="utf-8"))
        self.tree = json.loads((self.root / "trees" / key / f"{rev}.json").read_text(encoding="utf-8"))
    def has(self, p): return p in self.index
    def read(self, p):
        e = self.index[p]; s = e["sha256"]
        b = (self.root / "cas" / s[:2] / s).read_bytes()
        if hashlib.sha256(b).hexdigest() != s or len(b) != e["bytes"]:
            raise RuntimeError("cache object does not match its index identity: " + p)
        return b
    def sha(self, p): return self.index[p]["sha256"]
