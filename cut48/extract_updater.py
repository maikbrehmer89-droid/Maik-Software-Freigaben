import sys, marshal, zlib, gzip, re, base64, types
from pathlib import Path
from binary_patch47 import unpack,boot,prior,sha
b=Path(sys.argv[1]).read_bytes()
assert sha(b)==prior
_,rows,*_=unpack(b)
raw=next(zlib.decompress(payload) if r[4] else payload for name,r,payload in rows if name.rstrip(b'\0')==boot)
def walk(c):
    for k in c.co_consts:
        if isinstance(k,str):
            yield from re.findall(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)",k)
        if isinstance(k,types.CodeType):
            yield from walk(k)
blob,=walk(marshal.loads(raw))
Path(sys.argv[2]).write_bytes(gzip.decompress(base64.b64decode(blob)))
