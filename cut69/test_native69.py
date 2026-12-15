"""Execute the exact new Win64 machine code and original insertion/undo logic offline."""
from pathlib import Path
import math, struct, sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import *
from native69 import make, BASE, VARS
HOST=0x8900000
WIN=0x8900001
STACK=0x10000000
STOP=0x11000000
DATA=0x12000000
RADIX=216
SH=BASE+0x18fe3e0
def read4(u,a):return struct.unpack('<I',u.mem_read(a,4))[0]
def write4(u,a,v):u.mem_write(a,struct.pack('<I',v))
def write8(u,a,v):u.mem_write(a,struct.pack('<Q',v))
def open_emu(orig):
    b=make(orig);p=pefile.PE(data=b)
    u=Uc(UC_ARCH_X86,UC_MODE_64)
    u.mem_map(BASE,p.OPTIONAL_HEADER.SizeOfImage)
    u.mem_write(BASE,p.get_memory_mapped_image())
    for a,l in ((STACK,0x10000),(STOP,4096),(DATA,4096)):
        u.mem_map(a,l)
    write8(u,BASE+VARS['parent'],HOST)
    write8(u,BASE+VARS['window'],WIN)
    def mock(u,addr,size,_):
        if addr in {BASE+0x9490, STOP+16}:
            # Redirect native redraw/field updates only; all native shape and
            # history instructions execute unmodified.
            sp=u.reg_read(UC_X86_REG_RSP)
            u.reg_write(UC_X86_REG_RIP,struct.unpack('<Q',u.mem_read(sp,8))[0])
            u.reg_write(UC_X86_REG_RSP,sp+8)
    write8(u,BASE+0xb6f40,STOP+16)
    u.hook_add(UC_HOOK_CODE,mock)
    return u
def run(u,values,version=1,axis=0,sender=HOST,size=40):
    u.mem_write(DATA,struct.pack('<QIIQ',0x534c5431,size,0,DATA+64))
    u.mem_write(DATA+64,struct.pack('<qqqqII',*values,version,axis))
    sp=STACK+0xeff8
    write8(u,sp,STOP)
    for r,v in ((UC_X86_REG_RSP,sp),(UC_X86_REG_RCX,WIN),(UC_X86_REG_RDX,0x4a),
                (UC_X86_REG_R8,sender),(UC_X86_REG_R9,DATA)):
        u.reg_write(r,v)
    u.emu_start(BASE+0x4bc20,STOP,count=250000)
    assert u.reg_read(UC_X86_REG_RIP)==STOP,'path did not finish'
    return u.reg_read(UC_X86_REG_RAX)
def cnt(u):return read4(u,BASE+VARS['count'])
def shape(u,i):return struct.unpack('<I4x5di',u.mem_read(SH+i*RADIX,52))
source=Path(sys.argv[1]).read_bytes()
u=open_emu(source)
for i,(x,y,total,width) in enumerate(((73,30,93,13),(73,-30,93,13),(183,50,80,10),(183,-50,80,10),(158.505,15,36.01,13))):
    old=u.mem_read(SH,max(1,i*RADIX))
    assert run(u,tuple(round(z*1000) for z in (x,y,total,width)))==0x534c5401
    assert cnt(u)==i+1
    assert all(math.isclose(a,b,abs_tol=1e-10) for a,b in zip(shape(u,i),(5,x,y,total,width,0,-1))),shape(u,i)
    assert read4(u,BASE+0x123e3d4)==i # native undo snapshot count
    if i:assert u.mem_read(SH,i*RADIX)==old
assert run(u,(147000,-12000,36000,13000),axis=1)==0x534c5401
assert shape(u,5)==(5,147,-12,36,13,90,-1)
for values,options in [((0,0,500,700),{}),((0,0,13000,-1),{}),((0,0,1000000000,1),{}),
                        ((0,0,13000,6000),{'sender':0}),((0,0,13000,6000),{'version':6}),
                        ((0,0,13000,6000),{'axis':2}),((0,0,13000,6000),{'size':39})]:
    before=u.mem_read(SH,216*7)
    assert run(u,values,**options)==0
    assert cnt(u)==6 and u.mem_read(SH,216*7)==before
write4(u,BASE+VARS['tool'],1)
assert run(u,(0,0,13000,6000))==0
write4(u,BASE+VARS['tool'],0)
write4(u,BASE+VARS['count'],32768)
assert run(u,(0,0,13000,6000))==0 and cnt(u)==32768
print('PASS: native insertion, undo snapshot, negative coordinates, vertical, precision and fail-closed checks.')
