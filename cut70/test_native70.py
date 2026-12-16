"""Execute the real dispatcher, marking, and undo snapshot on synthetic shapes."""
from pathlib import Path
import struct
import unittest
import sys
import pefile
from unicorn import Uc, UC_ARCH_X86, UC_MODE_64, UC_HOOK_CODE
from unicorn.x86_const import (UC_X86_REG_RSP,UC_X86_REG_RCX,UC_X86_REG_RDX,
    UC_X86_REG_R8,UC_X86_REG_R9,UC_X86_REG_RAX,UC_X86_REG_RIP)
from native70 import BASE, DATA, make
src=Path(sys.argv.pop(1)).read_bytes()
HOST,WIN,STACK,STOP,PACKET=0x8900000,0x8900001,0x10000000,0x11000000,0x12000000
SH=BASE+DATA['shapes']; R=216
candidate=make(src)
p=pefile.PE(data=candidate)
assert p.verify_checksum()
HOOK=p.OPTIONAL_HEADER.ImageBase+0xb6f40  # InvalidateRect IAT; no real user32 in the offline test.
assert any(x.name==b'InvalidateRect' and x.address==HOOK for d in p.DIRECTORY_ENTRY_IMPORT for x in d.imports)

class Native(unittest.TestCase):
    def setUp(self):
        self.u=u=Uc(UC_ARCH_X86,UC_MODE_64)
        u.mem_map(BASE,p.OPTIONAL_HEADER.SizeOfImage)
        u.mem_write(BASE,p.get_memory_mapped_image())
        for a,l in ((STACK,65536),(STOP,4096),(PACKET,4096)):
            u.mem_map(a,l)
        self.at(BASE+DATA['parent'],'Q',HOST)
        self.at(BASE+DATA['window'],'Q',WIN)
        self.at(HOOK,'Q',STOP+16)
        u.mem_write(STOP+16,b'\xc3')
        self.at(BASE+DATA['selected'],'i',-1)
        self.at(BASE+DATA['count'],'i',0)
    def at(self,addr,fmt,*v):
        self.u.mem_write(addr,struct.pack('<'+fmt,*v))
    def create(self,i,kind,layer='',group=0):
        self.at(SH+i*R,'I4x5d',kind,5.+i,-12.,35.,21.,9.)
        self.at(SH+i*R+0x38,'i',group)
        self.u.mem_write(SH+i*R+0x70,layer.encode()+b'\0')
        self.at(BASE+DATA['count'],'i',i+1)
    def selected(self,i):
        self.at(BASE+DATA['selected'],'i',i)
    def layer(self,i):
        return bytes(self.u.mem_read(SH+i*R+112,64)).split(b'\0',1)[0].decode()
    def before_layer(self,i):
        return bytes(self.u.mem_read(SH+i*R,112))
    def execute(self,sender=HOST, size=0, payload=0, message=0x47525631):
        u=self.u
        self.at(PACKET,'QIIQ',message,size,0,payload)
        sp=STACK+0xeff8
        self.at(sp,'Q',STOP)
        for reg,val in ((UC_X86_REG_RSP,sp),(UC_X86_REG_RCX,WIN),(UC_X86_REG_RDX,0x4a),
                        (UC_X86_REG_R8,sender),(UC_X86_REG_R9,PACKET)):
            u.reg_write(reg,val)
        u.emu_start(BASE+0x4bc20,STOP,count=100000)
        assert u.reg_read(UC_X86_REG_RIP)==STOP
        return u.reg_read(UC_X86_REG_RAX)
    def test_exact_geometry_and_roundtrip(self):
        for i,k in enumerate((1,2,3,4,5,6)):self.create(i,k)
        before=[self.before_layer(i) for i in range(6)]
        for i in range(6):
            self.selected(i)
            self.assertEqual(self.execute(),0x47525601)
            self.assertEqual([self.layer(j) for j in range(6)],['GRAVUR' if i==j else ('0' if j<i else '') for j in range(6)])
            self.assertEqual(self.execute(),0x47525602)
        self.assertEqual(before,[self.before_layer(i) for i in range(6)])
    def test_group_and_undo_data(self):
        self.create(0,1,'',21);self.create(1,6,'',21);self.create(2,3,'PULS',12)
        before=bytes(self.u.mem_read(SH,3*R))
        self.selected(1)
        self.assertEqual(self.execute(),0x47525601)
        self.assertEqual([self.layer(i) for i in range(3)],['GRAVUR','GRAVUR','PULS'])
        self.assertEqual(bytes(self.u.mem_read(BASE+0x123e3e0,3*R)),before)
    def test_refused_cases(self):
        self.create(0,3,'PuLs')
        self.create(1,1,'',21);self.create(2,6,'GRAVUR',21)
        self.create(3,3,'0')
        before=bytes(self.u.mem_read(SH,4*R))
        for i in (-1,0,1,2,4,1000):
            self.selected(i)
            self.assertEqual(self.execute(),0)
        self.selected(3)
        for opts in ({'sender':HOST+15},{'size':32},{'payload':PACKET+64}):
            self.assertEqual(self.execute(**opts),0)
        self.at(BASE+DATA['measure'],'i',1)
        self.assertEqual(self.execute(),0)
        self.assertEqual(bytes(self.u.mem_read(SH,4*R)),before)

if __name__=='__main__':unittest.main()
