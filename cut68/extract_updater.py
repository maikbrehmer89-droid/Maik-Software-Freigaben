import sys, marshal, gzip, re, base64, types, hashlib
from pathlib import Path
import struct,zlib
def read(path):
    data=path.read_bytes()
    cookie=struct.Struct('!8sIIII64s'); row=struct.Struct('!iIIIBc')
    end=len(data)-cookie.size
    _,span,to,*_=cookie.unpack_from(data,end);base=len(data)-span;p=base+to
    while p<end:
        n,a,sz,raw,cmp,ty=row.unpack_from(data,p)
        name=data[p+row.size:p+n].rstrip(bytes(1));p+=n
        if name==b'M_M_Automotive_DXF_LCC_v9_10_133':
            v=data[base+a:base+a+sz]
            return {name.decode():zlib.decompress(v) if cmp else v}
    raise ValueError('Missing host module')
b=Path(sys.argv[1])
assert hashlib.sha256(b.read_bytes()).hexdigest()=='b2a9c4008d7a4f31af7825a6b37090a8c2e9051b70d5779cd2647a0958d69319'
raw=read(b)['M_M_Automotive_DXF_LCC_v9_10_133']
def walk(c):
    for k in c.co_consts:
        if isinstance(k,str):
            yield from re.findall(r"FromBase64String\('([A-Za-z0-9+/=]+)'\)",k)
        if isinstance(k,types.CodeType):
            yield from walk(k)
blob,=walk(marshal.loads(raw))
Path(sys.argv[2]).write_bytes(gzip.decompress(base64.b64decode(blob)))



