from pathlib import Path
import struct,zlib,sys,marshal
def read(p):
 d=Path(p).read_bytes()
 end=len(d)-88;c=struct.Struct('!8sIIII64s')
 _,span,off,l,*_=c.unpack_from(d,end)
 b=len(d)-span
 row=struct.Struct('!iIIIBc')
 s=b+off; out={}
 while s<end:
  n,off,sz,raw,cmp,ty=row.unpack_from(d,s)
  name=d[s+row.size:s+n].strip(b'\0').decode()
  raw=d[b+off:b+off+sz]
  out[name]=zlib.decompress(raw) if cmp else raw
  s+=n
 return out
