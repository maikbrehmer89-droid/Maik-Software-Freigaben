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
if __name__=='__main__':
 a=read(sys.argv[1])
 for key in ('mm_original_main.bin','M_M_Automotive_DXF_LCC_v9_10_133'):
  print(key)
  for c in walk(marshal.loads(a[key])):
   if len(sys.argv)>2:
    if c.co_name in sys.argv[2:]:dis.dis(c)
   elif any(x in c.co_name for x in ('pack','nest','contour','geom')):
    print(c.co_name,c.co_varnames[:c.co_argcount],'calls:',','.join(n for n in c.co_names if ('nest' in n or 'pack' in n or 'contour' in n or 'geo' in n)))
