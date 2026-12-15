"""Start the actual packaged QA app in a scratch profile; no user data or updates."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import os,subprocess,sys,time
u=c.WinDLL("user32")
u.GetWindowTextW.argtypes=[w.HWND,w.LPWSTR,c.c_int]
u.IsWindowVisible.argtypes=[w.HWND]
callback=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
u.EnumWindows.argtypes=[callback,w.LPARAM]
base=Path(sys.argv[1]).resolve();directory=Path(sys.argv[2]).resolve()
directory.mkdir(parents=True,exist_ok=False)
marker=len(sys.argv)>3 and sys.argv[3]=="marker"
p=subprocess.Popen([str(base)],cwd=directory,env={**os.environ,"CAD_SLOT_QA":("1" if marker else "0"),"APPDATA":str(directory),
    "LOCALAPPDATA":str(directory),"USERPROFILE":str(directory),"HOME":str(directory)})
try:
    end=time.monotonic()+70
    while time.monotonic()<end:
        found=[]
        @callback
        def collect(h,_):
            if u.IsWindowVisible(h):
                title=c.create_unicode_buffer(512);u.GetWindowTextW(h,title,len(title))
                if title.value.startswith("CAD Designer 1.3.69") and (("Langloch-Test" in title.value)==marker):
                    found.append(title.value)
            return True
        u.EnumWindows(collect,0)
        if found:
            print("PASS packaged 1.3.69 startup:",found[0]);break
        if p.poll() is not None:raise AssertionError(f"Package exited: {p.returncode}")
        time.sleep(.25)
    else:raise AssertionError("Expected package title not found")
finally:
    if p.poll() is None:
        subprocess.run(["taskkill","/PID",str(p.pid),"/T","/F"],check=False,
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        p.wait(timeout=15)
