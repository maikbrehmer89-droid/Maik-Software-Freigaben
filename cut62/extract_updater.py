import sys, marshal, gzip, re, base64, types, hashlib
from pathlib import Path
from scan import read
b=Path(sys.argv[1])
assert hashlib.sha256(b.read_bytes()).hexdigest()=='68e86800ee6049a85c64361d95ec6656a056822390f98e6f52e4d3c9dcab006a'
raw=read(b)['M_M_Automotive_DXF_LCC_v9_10_133']
def walk(c):
    for k in c.co_consts:
        if isinstance(k,str):
            yield from re.findall(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)",k)
        if isinstance(k,types.CodeType):
            yield from walk(k)
blob,=walk(marshal.loads(raw))
Path(sys.argv[2]).write_bytes(gzip.decompress(base64.b64decode(blob)))


