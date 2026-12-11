from ctypes import WinDLL, Structure, POINTER, byref, c_size_t, c_ssize_t, c_void_p
from ctypes.wintypes import BOOL, HWND, DWORD, UINT, POINT, RECT, HDC
from pathlib import Path
import tempfile, subprocess, os, sys, tkinter as tk, time

u=WinDLL("user32",use_last_error=True)
kernel=WinDLL("kernel32",use_last_error=True)
class CursorInfo(Structure):
    _fields_=[("size",DWORD),("flags",DWORD),("cursor",c_void_p),("point",POINT)]
class ThreadInfo(Structure):
    _fields_=[("size",DWORD),("flags",DWORD),("active",HWND),("focus",HWND),("capture",HWND),
              ("menu",HWND),("move",HWND),("caret",HWND),("rect",RECT)]
from ctypes import sizeof, c_wchar_p
u.FindWindowExW.argtypes=[HWND,HWND,c_wchar_p,c_wchar_p];u.FindWindowExW.restype=HWND
u.PostMessageW.argtypes=[HWND,UINT,c_size_t,c_ssize_t];u.PostMessageW.restype=BOOL
u.SetCursor.argtypes=[c_void_p];u.SetCursor.restype=c_void_p
u.LoadCursorW.argtypes=[c_void_p,c_void_p];u.LoadCursorW.restype=c_void_p
u.GetCursorInfo.argtypes=[POINTER(CursorInfo)];u.GetCursorInfo.restype=BOOL
u.GetWindowThreadProcessId.argtypes=[HWND,POINTER(DWORD)];u.GetWindowThreadProcessId.restype=DWORD
u.GetGUIThreadInfo.argtypes=[DWORD,POINTER(ThreadInfo)];u.GetGUIThreadInfo.restype=BOOL
u.AttachThreadInput.argtypes=[DWORD,DWORD,BOOL];u.AttachThreadInput.restype=BOOL
u.SetForegroundWindow.argtypes=[HWND];u.SetForegroundWindow.restype=BOOL
u.ClientToScreen.argtypes=[HWND,POINTER(POINT)];u.ClientToScreen.restype=BOOL
u.SetCursorPos.argtypes=[c_ssize_t,c_ssize_t];u.SetCursorPos.restype=BOOL
u.GetDC.argtypes=[HWND];u.GetDC.restype=HDC
u.ReleaseDC.argtypes=[HWND,HDC];u.ReleaseDC.restype=BOOL
u.RedrawWindow.argtypes=[HWND,c_void_p,c_void_p,UINT];u.RedrawWindow.restype=BOOL
g=WinDLL("gdi32",use_last_error=True)
g.GetPixel.argtypes=[HDC,c_ssize_t,c_ssize_t];g.GetPixel.restype=DWORD
kernel.GetCurrentThreadId.restype=DWORD
assert sys.platform=="win32"
cad=Path(sys.argv[1]).resolve()
expect=sys.argv[2] if len(sys.argv)>2 else "baseline"
with tempfile.TemporaryDirectory(prefix="cut-cursor-") as tmp:
    root=tk.Tk();root.title("Windows cursor test host");root.geometry("920x680+35+35")
    frame=tk.Frame(root);frame.pack(fill="both",expand=True)
    root.update()
    child=subprocess.Popen([str(cad)],cwd=tmp,env={**os.environ,"CAD_MM_NATIVE_PARENT":str(frame.winfo_id()),
                            "CAD_MM_INBOX":tmp,"CAD_MM_REVERSE_VIEW":"0"})
    attached=False
    def pump(sec=.08):
        end=time.monotonic()+sec
        while time.monotonic()<end:
            root.update();time.sleep(.005)
    def wait(fn):
        end=time.monotonic()+8
        while time.monotonic()<end:
            root.update()
            v=fn()
            if v:return v
            time.sleep(.015)
        raise AssertionError("Windows editor did not reach expected state")
    def cursor():
        c=CursorInfo(size=sizeof(CursorInfo))
        assert u.GetCursorInfo(byref(c))
        return c.flags,c.cursor
    def marker(x,y):
        u.RedrawWindow(editor,None,None,0x101)
        dc=u.GetDC(editor)
        assert dc
        try:
            marks=[g.GetPixel(dc,x+8,y),g.GetPixel(dc,x,y+8)]
            assert 0xFFFFFFFF not in marks,("cannot read drawing surface",marks)
            return marks
        finally:u.ReleaseDC(editor,dc)
    def capture(tid):
        x=ThreadInfo(size=sizeof(ThreadInfo))
        return x.capture if u.GetGUIThreadInfo(tid,byref(x)) else None
    def point(x,y):
        p=POINT(x,y)
        assert u.ClientToScreen(editor,byref(p))
        assert u.SetCursorPos(p.x,p.y)
    def post(msg,x,y,flags=0):
        assert u.PostMessageW(editor,msg,flags,x+(y<<16))
    try:
        editor=wait(lambda:u.FindWindowExW(frame.winfo_id(),None,"CADMMEmbeddedDrawing",None))
        u.SetForegroundWindow(root.winfo_id())
        pump(.25)
        tid=u.GetWindowThreadProcessId(editor,None)
        current=kernel.GetCurrentThreadId()
        arrow=u.LoadCursorW(None,c_void_p(32512))
        for tool,slot in [("line",2),("rectangle",3)]:
            x=8+slot*22+5
            post(0x201,x,45,1);post(0x202,x,45)
            pump()
            point(365,300);post(0x200,365,300)
            pump()
            print(tool,"normal",cursor(),flush=True)
            if expect=="baseline":assert marker(365,300)!=[0xFFFFFF,0xFFFFFF]
            elif not(cursor()[0]&1 and cursor()[1]):assert marker(365,300)==[0xFFFFFF,0xFFFFFF]
            post(0x201,365,300,1)
            wait(lambda:capture(tid)==editor)
            # The runner can report system suppression (for example on a
            # desktop without a physical mouse). If not, inject a clear.
            if cursor()[0]&1:
                attached=bool(u.AttachThreadInput(current,tid,True))
                u.SetCursor(None)
            hidden=cursor()
            print(tool,"drawing-without-hardware-cursor",hidden,flush=True)
            assert not (hidden[0]&1 and hidden[1]),"could not establish absent hardware cursor"
            for mx,my in [(460,340),(494,363)]:
                point(mx,my);post(0x200,mx,my,1)
                pump()
                observed=cursor()
                marks=marker(mx,my)
                print(tool,"move-while-drawing",observed,marks,flush=True)
                if expect=="baseline":assert not (observed[0]&1 and observed[1]) and marks!=[0xFFFFFF,0xFFFFFF]
                else:assert (observed[0]&1 and observed[1]) or marks==[0xFFFFFF,0xFFFFFF]
            post(0x202,494,363)
            pump()
            assert capture(tid)!=editor
            assert marker(494,363)!=[0xFFFFFF,0xFFFFFF],"reticle remained after drawing"
            if attached:u.AttachThreadInput(current,tid,False);attached=False
            u.SetCursor(arrow)
        print("PASS",expect,"line and rectangle cursor state during capture")
    finally:
        if attached:u.AttachThreadInput(current,tid,False)
        if child.poll() is None:child.terminate()
        child.wait(timeout=10)
        root.destroy()
