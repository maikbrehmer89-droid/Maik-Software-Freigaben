import base64, hashlib, struct, sys, zlib
from pathlib import Path
import zstandard
inp,out=map(Path,sys.argv[1:3])
d=inp.read_bytes()
row=struct.Struct('!iIIIBc');cookie=struct.Struct('!8sIIII64s')
end=len(d)-cookie.size
magic,span,to,tl,pv,dll=cookie.unpack_from(d,end)
base=len(d)-span
p=base+to
while p<end:
 n,a,sz,raw,cmp,ty=row.unpack_from(d,p)
 name=d[p+row.size:p+n].rstrip(b'\0');p+=n
 if name==b'CADDesignerEmbedded.exe':
  v=d[base+a:base+a+sz];old=zlib.decompress(v) if cmp else v;break
else:raise AssertionError('No published native editor')
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(old)=='f4240692c17c27fed2c0b61a0cb518949620fd5c8232b275833c42d602cda73b'
pieces=sorted(Path(__file__).parent.glob('native64.part*'))
assert pieces
patch=base64.b64decode(b''.join(p.read_bytes() for p in pieces),validate=True)
new=zstandard.ZstdDecompressor(dict_data=zstandard.ZstdCompressionDict(old,dict_type=zstandard.DICT_TYPE_RAWCONTENT),max_window_size=2048).decompress(patch)
assert sha(new)==Path(__file__).with_name('native64.sha').read_text().strip()
out.write_bytes(new)
