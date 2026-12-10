import sys, marshal, gzip, re, base64, types, hashlib
from pathlib import Path
from scan import read
b=Path(sys.argv[1])
assert hashlib.sha256(b.read_bytes()).hexdigest()=='1376f1fe8e17a9402d5aa7be7bcd1fcba458784defc5e20a0945fe8fe648537e'
raw=read(b)['M_M_Automotive_DXF_LCC_v9_10_133']
def walk(c):
    for k in c.co_consts:
        if isinstance(k,str):
            yield from re.findall(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)",k)
        if isinstance(k,types.CodeType):
            yield from walk(k)
blob,=walk(marshal.loads(raw))
Path(sys.argv[2]).write_bytes(gzip.decompress(base64.b64decode(blob)))


