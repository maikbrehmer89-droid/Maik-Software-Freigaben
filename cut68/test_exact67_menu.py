from pathlib import Path
import struct
import os
import unittest
import pefile
from unicorn import Uc,UC_ARCH_X86,UC_MODE_64,UC_HOOK_CODE
from unicorn.x86_const import *
from add_exact67_menu import BASE,CODE,CAVE,CANVAS_PROC,make

ROOT=Path(__file__).parent
ORIG=Path(os.environ.get('CAD67_BASE_EDITOR', ROOT/'../../cad-slot-recheck/CADDesignerEmbedded.exe')).read_bytes()

class Test(unittest.TestCase):
 def setUp(self):
    self.data=make(ORIG)
    p=self.p=pefile.PE(data=self.data)
    self.u=Uc(UC_ARCH_X86,UC_MODE_64)
    self.u.mem_map(BASE,p.OPTIONAL_HEADER.SizeOfImage)
    for s in p.sections:self.u.mem_write(BASE+s.VirtualAddress,s.get_data())
    self.u.mem_map(0x70000000,0x20000)
    self.u.reg_write(UC_X86_REG_RSP,0x7001e000)
    self.u.reg_write(UC_X86_REG_RBP,0x7001e080)
    self.u.reg_write(UC_X86_REG_RBX,50)
    self.u.reg_write(UC_X86_REG_RDI,75)
    self.u.reg_write(UC_X86_REG_R12,BASE+0x2000)
    self.u.reg_write(UC_X86_REG_R14,0x806)
    self.w(0x1fbe3fc,2);self.w(0x10bd2e4,4)
    self.u.mem_write(BASE+0x1fbe400,b'\0\1\1\0'+bytes(0x7ffc))
    self.messages=[]

 def w(self,a,v):self.u.mem_write(BASE+a,struct.pack('<I',v))
 def r(self,a):return struct.unpack('<I',self.u.mem_read(BASE+a,4))[0]
 def run_until(self,start,ends,functions):
    got=[]
    def on_code(u,ip,size,_):
        rva=ip-BASE
        if rva in ends:got.append(rva);u.emu_stop();return
        if rva not in functions:return
        functions[rva](u)
        rsp=u.reg_read(UC_X86_REG_RSP)
        assert rsp%16==8
        ret=struct.unpack('<Q',u.mem_read(rsp,8))[0]
        u.reg_write(UC_X86_REG_RIP,ret)
        u.reg_write(UC_X86_REG_RSP,rsp+8)
    h=self.u.hook_add(UC_HOOK_CODE,on_code)
    try:self.u.emu_start(BASE+start,0,count=20000)
    finally:self.u.hook_del(h)
    self.assertEqual(len(got),1)
    return got[0]

 def first(self,hit):
    self.u.reg_write(UC_X86_REG_EAX,hit & 0xffffffff)
    self.run_until(0x4dfe3,{0x4e044},{0x9490:lambda u:None})
    return self.u.reg_read(UC_X86_REG_R13D)&0xffffffff
 def append(self):
    def call(u):
        a=u.reg_read(UC_X86_REG_RCX);fl=u.reg_read(UC_X86_REG_EDX)
        cmd=u.reg_read(UC_X86_REG_R8D);p=u.reg_read(UC_X86_REG_R9)
        self.messages.append((a,fl,cmd,u.mem_read(p,24).decode('utf-16le').split('\0')[0]))
    self.run_until(0x4e169,{0x4e16f},{0x2000:call})
 def dispatch(self,command):
    def cleanup(u):self.messages.append(('cleanup',self.r(0x1fbe3fc)))
    self.u.reg_write(UC_X86_REG_ESI,command)
    return self.run_until(0x4e1b3,{0x4bfad,0x4e1bf},{0x18ea0:cleanup,0x9490:lambda u:None})
 def test_menu_hit_confirm_route(self):
    self.assertEqual(self.first(1),1)
    self.assertEqual(self.r(0xbd1d0),1)
    self.assertEqual(self.r(0x1fbe3fc),2)
    self.append()
    self.assertEqual(self.messages,[(0x806,0,4096,'Bereinigen…')])
    self.assertEqual(self.dispatch(4096),0x4bfad)
    self.assertEqual(self.messages[-1],('cleanup',2))
    self.assertEqual(self.r(0x1fbe3fc),2)
 def test_cancel_and_empty_canvas(self):
    self.assertEqual(self.first(-1),0xffffffff)
    self.assertEqual(self.dispatch(0),0x4bfad)
    self.assertEqual(self.messages,[])
    self.assertEqual(self.r(0x1fbe3fc),2)
    self.w(0x10bd2e4,0); self.append()
    self.assertEqual(self.messages,[(0x806,1,4096,'Bereinigen…')])
 def test_legacy_hover_keeps_existing_semantics(self):
    self.first(1)
    self.assertEqual(self.dispatch(5),0x4e1bf)
    self.assertEqual(self.r(0x1fbe3fc),0)
    self.assertEqual(self.u.mem_read(BASE+0x1fbe400,0x8000),bytes(0x8000))
    self.assertEqual(self.u.reg_read(UC_X86_REG_RDI),75)
    self.assertEqual(self.u.reg_read(UC_X86_REG_ESI),4)
 def test_legacy_empty_keeps_existing_semantics(self):
    self.first(-1)
    self.assertEqual(self.dispatch(2),0x4e1bf)
    self.assertEqual(self.r(0x1fbe3fc),2)
 def test_only_approved_input_and_unwind(self):
    with self.assertRaises(ValueError):make(ORIG+b'X')
    original=pefile.PE(data=ORIG)
    self.assertEqual(self.p.generate_checksum(),self.p.OPTIONAL_HEADER.CheckSum)
    self.assertEqual(len(original.DIRECTORY_ENTRY_EXCEPTION)+1,len(self.p.DIRECTORY_ENTRY_EXCEPTION))
    fn=self.p.DIRECTORY_ENTRY_EXCEPTION[-1].struct
    self.assertEqual(fn.BeginAddress,CAVE)
    self.assertEqual(fn.UnwindData,CANVAS_PROC[2])
    self.assertGreaterEqual(CODE-CAVE,self.p.DIRECTORY_ENTRY_EXCEPTION[-1].unwindinfo.SizeOfProlog)
    self.assertEqual(self.p.get_data(0x18ea0,0x80e),original.get_data(0x18ea0,0x80e))
    self.assertEqual(self.p.sections[1].get_data(),original.sections[1].get_data())
if __name__=='__main__':unittest.main()
