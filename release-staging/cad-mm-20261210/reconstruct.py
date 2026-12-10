from pathlib import Path
import hashlib, sys, urllib.request, zipfile, io
import zstandard as zstd
p=Path(__file__).parent/'payload'
o=Path(sys.argv[1]);o.mkdir(exist_ok=True)
def require(data, digest):
    if hashlib.sha256(data).hexdigest()!=digest: raise ValueError('Artifact checksum mismatch')
    return data
def download(suffix):
    with urllib.request.urlopen('https://github.com/maikbrehmer89-droid/Maik-Software-Freigaben/releases/download/'+suffix,timeout=60) as r: return r.read()
old=require(download('mm-automotive-v9.10.142/MM_Automotive_Windows_9.10.142.zip'),'b734c4f1020aaec172d9d9ed4e5fcc562c6cffcee79458344fb50c7bdcc532cd')
with zipfile.ZipFile(io.BytesIO(old)) as f:
    base=require(f.read('M_M_Automotive_DXF_LCC.exe'),'5bf6d552ddc7a1d571eff4131125cb270905cc1566f3bd6000155e8acb4b925c')
delta=require(b''.join((p/f'patch.part{i:02}').read_bytes() for i in range(12)),'ee900dabe0cedbca959bc8080df9f1e1d9b495871e4cde28f79b0e147a99da72')
d=zstd.ZstdCompressionDict(base,dict_type=zstd.DICT_TYPE_RAWCONTENT)
candidate=require(zstd.ZstdDecompressor(dict_data=d,max_window_size=262144).decompress(delta),'0302381b67fc5b13ac2b7f8478eab0a8364e9bcdbd030f10aa5aacd4ecb481a2')
assert len(candidate)==124905772
free=require(b''.join((p/f'free.part{i:02}').read_bytes() for i in range(2)),'f1262400caba013a0761e3a26344e31d419585562ced529817bf1295a8f5f529')
d=zstd.ZstdCompressionDict(candidate,dict_type=zstd.DICT_TYPE_RAWCONTENT)
candidate=require(zstd.ZstdDecompressor(dict_data=d,max_window_size=262144).decompress(free),'7dd72dba67c01beb0013e9bd0559170d6fe05c46cf07ca548b0f228f8c665100')
assert len(candidate)==124905167
with zipfile.ZipFile(o/'combo.zip','w',zipfile.ZIP_DEFLATED,compresslevel=3) as f:
    zi=zipfile.ZipInfo('CADDesigner2D.exe',(2026,12,10,0,0,0)); zi.create_system=0
    f.writestr(zi,candidate,compress_type=zipfile.ZIP_DEFLATED,compresslevel=3)
(o/'bridge.zip').write_bytes(require((p/'bridge-free.zip').read_bytes(),'ebe7c2c489fd3193e418b87d78fd3eb0f4a198fdbe1845ccea50a9a14eba22a7'))
(o/'original.zip').write_bytes(require(download('cad-designer-2d-v1.3.37/CAD_Designer_2D_V1_3_37_Update.zip'),'d5ef61084645b2df9e7417b9442726be2f8796b164ecf8de43d25a3ca5b20d4d'))
print('Exact full candidate reconstructed with verified public base and private delta.')
