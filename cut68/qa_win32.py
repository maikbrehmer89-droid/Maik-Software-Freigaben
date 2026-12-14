"""QA for the exact published 1.3.66 embedded CAD editor.
Only uses disposable DXF geometry and a disposable APPDATA/profile. No LCC.
Run with native Python 3.12 or Wine Win64 Python for compatibility-only QA.
"""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import os, subprocess, sys, time
u=c.WinDLL("user32",use_last_error=True)
kernel=c.WinDLL("kernel32",use_last_error=True)
wp=c.c_size_t; lp=c.c_ssize_t
def bind(lib,name,result,*args):
    f=getattr(lib,name);f.restype=result;f.argtypes=args;return f
make=bind(u,"CreateWindowExW",w.HWND,w.DWORD,w.LPCWSTR,w.LPCWSTR,w.DWORD,c.c_int,c.c_int,c.c_int,c.c_int,w.HWND,w.HMENU,w.HINSTANCE,c.c_void_p)
find_child=bind(u,"FindWindowExW",w.HWND,w.HWND,w.HWND,w.LPCWSTR,w.LPCWSTR)
ctrl=bind(u,"GetDlgItem",w.HWND,w.HWND,c.c_int)
post=bind(u,"PostMessageW",w.BOOL,w.HWND,w.UINT,wp,lp)
send_raw=bind(u,"SendMessageTimeoutW",lp,w.HWND,w.UINT,wp,lp,w.UINT,w.UINT,c.POINTER(wp))
redraw=bind(u,"RedrawWindow",w.BOOL,w.HWND,c.c_void_p,c.c_void_p,w.UINT)
pid=bind(u,"GetWindowThreadProcessId",w.DWORD,w.HWND,c.POINTER(w.DWORD))
classname=bind(u,"GetClassNameW",c.c_int,w.HWND,w.LPWSTR,c.c_int)
title=bind(u,"GetWindowTextW",c.c_int,w.HWND,w.LPWSTR,c.c_int)
visible=bind(u,"IsWindowVisible",w.BOOL,w.HWND)
cb_type=c.WINFUNCTYPE(w.BOOL,w.HWND,lp)
enum=bind(u,"EnumWindows",w.BOOL,cb_type,lp)
enum_children=bind(u,"EnumChildWindows",w.BOOL,w.HWND,cb_type,lp)
peek=bind(u,"PeekMessageW",w.BOOL,c.POINTER(w.MSG),w.HWND,w.UINT,w.UINT,w.UINT)
translate=bind(u,"TranslateMessage",w.BOOL,c.POINTER(w.MSG))
dispatch=bind(u,"DispatchMessageW",lp,c.POINTER(w.MSG))
module=bind(kernel,"GetModuleHandleW",w.HMODULE,w.LPCWSTR)
def pump():
    msg=w.MSG()
    while peek(c.byref(msg),None,0,0,1):translate(c.byref(msg));dispatch(c.byref(msg))
def wait(fn,desc,seconds=15):
    until=time.monotonic()+seconds
    while time.monotonic()<until:
        pump()
        if z:=fn():return z
        time.sleep(.025)
    raise RuntimeError(desc)
def send(h,cmd,x=0,y=0):
    out=wp();assert h and send_raw(h,cmd,x,y,2,2000,c.byref(out)),(h,cmd,c.get_last_error())
    return out.value
def click(h,x,y):
    arg=x+(y<<16);assert post(h,0x201,1,arg);assert post(h,0x202,0,arg)
def dobutton(h,id):
    assert ctrl(h,id)
    assert post(ctrl(h,id),0xF5,0,0)
def txt(fn,h):
    b=c.create_unicode_buffer(512);fn(h,b,len(b));return b.value
def get(h):
    b=c.create_unicode_buffer(700);send(h,0xD,len(b),c.addressof(b));return b.value
def put(h,s):
    b=c.create_unicode_buffer(s);send(h,0xC,0,c.addressof(b))
def windows(process):
    out=[]
    @cb_type
    def add(h,l):
        p=w.DWORD();pid(h,c.byref(p))
        if p.value==process.pid and visible(h):out.append(h)
        return True
    enum(add,0)
    return out
def window(p,fn):return next((h for h in windows(p) if fn(h)),None)
def child_controls(h):
    out=[]
    @cb_type
    def add(q,l):
        if visible(q):out.append(q)
        return True
    enum_children(h,add,0)
    return out
def find_edit(h):
    for i in (1152,1148):
        if f:=ctrl(h,i):
            if txt(classname,f)=="Edit":return f
            if arr:=[q for q in child_controls(f) if txt(classname,q)=="Edit"]:return arr[0]
    arr=[q for q in child_controls(h) if txt(classname,q)=="Edit"]
    return arr[-1] if arr else None
def choose_output(h,path):
    edit=wait(lambda:find_edit(h),"PDF dateinamenfeld nicht gefunden")
    put(edit,"")
    for ch in str(path):send(edit,0x102,ord(ch))
    if get(edit)!=str(path):
        # Some compatibility-run dialogs require programmatic set instead.
        put(edit,str(path))
    assert get(edit)==str(path),(get(edit),path)
    dobutton(h,1)
    wait(lambda:path.exists() and path.stat().st_size>100,"PDF was not created",20)

