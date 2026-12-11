from pathlib import Path
import ctypes
import os
import struct
import zlib
import marshal
import sys
import types
import tempfile
import hashlib
import time
import tkinter as tk
import ezdxf

d=Path(sys.argv[1]).read_bytes()
c=struct.Struct('!8sIIII64s')
e=struct.Struct('!iIIIBc')
q=len(d)-c.size
magic,span,to,tl,pv,dll=c.unpack_from(d,q)
base=len(d)-span;at=base+to
entries={}
while at<q:
    n,off,sz,raw,cmp,ty=e.unpack_from(d,at)
    key=d[at+e.size:at+n].rstrip(b'\0').decode();at+=n
    data=d[base+off:base+off+sz]
    entries[key]=(ty,zlib.decompress(data) if cmp else data)
pyz=next(data for ty,data in entries.values() if ty==b'z')
toc=dict(marshal.loads(pyz[struct.unpack_from('!i',pyz,8)[0]:]))
def embedded_code(name):
    _,a,b=toc[name]
    return marshal.loads(zlib.decompress(pyz[a:a+b]))

import subprocess
from collections import Counter
if sys.platform!="win32":
    raise RuntimeError("Run this only in the Windows test sandbox.")
with tempfile.TemporaryDirectory(prefix="cut43-langloch-") as tmp:
    home=Path(tmp)
    cad=home/"CADDesignerEmbedded.exe"
    cad.write_bytes(entries["CADDesignerEmbedded.exe"][1])
    inbox=home/"inbox";inbox.mkdir()
    root=tk.Tk();root.geometry("920x680+35+35")
    frame=tk.Frame(root);frame.pack(fill="both",expand=True)
    root.update()
    child=subprocess.Popen([str(cad)],env={**os.environ,"CAD_MM_NATIVE_PARENT":str(frame.winfo_id()),
                                             "CAD_MM_INBOX":str(inbox),"CAD_MM_REVERSE_VIEW":"0"})
    u=ctypes.WinDLL("user32")
    hwnd=ctypes.c_void_p
    ptr=ctypes.c_size_t
    signed=ctypes.c_ssize_t
    u.FindWindowExW.argtypes=[hwnd,hwnd,ctypes.c_wchar_p,ctypes.c_wchar_p];u.FindWindowExW.restype=hwnd
    u.PostMessageW.argtypes=[hwnd,ctypes.c_uint,ptr,signed];u.PostMessageW.restype=ctypes.c_int
    u.RedrawWindow.argtypes=[hwnd,hwnd,hwnd,ctypes.c_uint];u.RedrawWindow.restype=ctypes.c_int
    u.GetDlgItem.argtypes=[hwnd,ctypes.c_int];u.GetDlgItem.restype=hwnd
    u.SendMessageTimeoutW.argtypes=[hwnd,ctypes.c_uint,ptr,signed,ctypes.c_uint,ctypes.c_uint,ctypes.POINTER(ptr)]
    u.SendMessageTimeoutW.restype=signed
    def wait(fn):
        until=time.monotonic()+13
        while time.monotonic()<until:
            root.update()
            x=fn()
            if x:return x
            time.sleep(.035)
        raise AssertionError("Windows editor did not reach expected state")
    def message(w,m,v,buffer):
        r=ptr()
        if not u.SendMessageTimeoutW(w,m,v,ctypes.addressof(buffer),2,2000,ctypes.byref(r)):
            raise AssertionError("Cannot use numeric control")
    def text(n):
        buffer=ctypes.create_unicode_buffer(80)
        message(u.GetDlgItem(editor,n),0xD,80,buffer)
        return buffer.value
    def digits(n,v):
        buffer=ctypes.create_unicode_buffer(v)
        message(u.GetDlgItem(editor,n),0xC,0,buffer)
    def click(x,y):
        packed=x+(y<<16)
        u.PostMessageW(editor,0x201,1,packed);u.PostMessageW(editor,0x202,0,packed)
    def tool():
        # Width 920 uses the 22-pixel raster in the native tool strip.
        click(8+6*22+5,45)
    def switch_length():
        # Hit registration is refreshed during native WM_PAINT, not when
        # the numeric control first reflects the tool selection.
        u.RedrawWindow(editor,None,None,0x101)
        root.update();time.sleep(.18)
        click(428,122)
    def put(x,y):
        for i,v in ((101,"22"),(102,"7"),(103,x),(104,y)):digits(i,v)
        u.PostMessageW(editor,0x111,13,0)
    try:
        editor=wait(lambda:u.FindWindowExW(frame.winfo_id(),None,"CADMMEmbeddedDrawing",None))
        tool()
        wait(lambda:text(101).startswith("60"))
        switch_length()
        wait(lambda:text(101).startswith("40"))
        put("17.5","70")
        wait(lambda:text(101).startswith("22") and text(103).replace(",",".").startswith("17.5"))
        switch_length()
        wait(lambda:text(101).startswith("29"))
        switch_length()
        wait(lambda:text(101).startswith("22"))
        tool()
        wait(lambda:text(101).startswith("40"))
        put("97.5","70")
        wait(lambda:text(101).startswith("22") and text(103).replace(",",".").startswith("97.5"))
        u.PostMessageW(editor,0x805C,0,0)
        artifact=wait(lambda:next(iter(inbox.glob("*.dxf")),None))
        doc=ezdxf.readfile(artifact)
        assert int(doc.units)==4
        arcs=[(float(e.dxf.center.x),float(e.dxf.center.y),float(e.dxf.radius)) for e in doc.modelspace().query("ARC")]
        expect=[(6.5,70,3.5),(28.5,70,3.5),(86.5,70,3.5),(108.5,70,3.5)]
        assert sorted(arcs)==expect,arcs
        assert len(doc.modelspace().query("LINE"))==4
        print("PASS: native Langloch entry 22 x 7, toggle gives 29 mm, two exact slot centres on Windows.")
    finally:
        if child.poll() is None:child.terminate()
        child.wait(timeout=10)
        root.destroy()
