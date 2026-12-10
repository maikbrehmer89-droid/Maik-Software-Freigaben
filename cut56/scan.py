import sys,marshal,zipfile,zlib,struct,types,dis
from pathlib import Path
def read(p):
 d=Path(p).read_bytes()
 if d[:2]==b'PK':
  with zipfile.ZipFile(p) as z:d=z.read('CADDesigner2D.exe')
 e=len(d)-88;_,span,o,*_=struct.unpack_from('!8sIIII64s',d,e);b=len(d)-span;p=b+o;st=struct.Struct('!iIIIBc');out={}
 while p<e:
  n,o,s,raw,c,t=st.unpack_from(d,p);k=d[p+st.size:p+n].strip(b'\0').decode();v=d[b+o:b+o+s];out[k]=zlib.decompress(v) if c else v;p+=n
 return out
def walk(x):
 yield x
 for c in x.co_consts:
  if isinstance(c,types.CodeType):yield from walk(c)

