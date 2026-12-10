import sys, marshal, gzip, re, base64, types, hashlib
from pathlib import Path
from inspect_members import read
b=Path(sys.argv[1])
assert hashlib.sha256(b.read_bytes()).hexdigest()=='0bb6e94de98e9a9c5c9118a1f315dfbf1575f5ff287ee905d31f6ed053d39887'
raw=read(b)['M_M_Automotive_DXF_LCC_v9_10_133']
def walk(c):
    for k in c.co_consts:
        if isinstance(k,str):
            yield from re.findall(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)",k)
        if isinstance(k,types.CodeType):
            yield from walk(k)
blob,=walk(marshal.loads(raw))
Path(sys.argv[2]).write_bytes(gzip.decompress(base64.b64decode(blob)))
