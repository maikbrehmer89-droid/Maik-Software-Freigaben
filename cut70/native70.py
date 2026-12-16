"""Add the toolbar command to the verified Win32 editor without changing its drawing functions."""
import hashlib
import struct
import pefile
from capstone import Cs, CS_ARCH_X86, CS_MODE_64
from keystone import Ks, KS_ARCH_X86, KS_MODE_64

BASE = 0x140000000
EXPECTED = "4c9006fdf4e67088ea75471c8292b1966431c020d8279c1cc75ef7863b095997"
ENTRY, STUB, RETURN, REFUSE, LEGACY, TOGGLE = 0x539e11a, 0x539e260, 0x4bc7c, 0x539e247, 0x539e24c, 0x29310
DATA = dict(parent=0x123e398, window=0x123e3c8, measure=0x346e610,
            selected=0xbd1d0, count=0x10bd2e4, shapes=0x18fe3e0)

def make(original):
    if hashlib.sha256(original).hexdigest()!=EXPECTED:
        raise ValueError("Wrong 1.3.69 editor")
    p=pefile.PE(data=original)
    b=bytearray(original)
    off=p.get_offset_from_rva
    spec=f"""
      cmp qword ptr [rdi],0x47525631
      jne {BASE+LEGACY:#x}
      mov rax,qword ptr [rip+@parent@]
      test rax,rax
      jz refused
      cmp rax,rbx
      jne refused
      cmp rsi,qword ptr [rip+@window@]
      jne refused
      cmp dword ptr [rdi+8],0
      jne refused
      cmp qword ptr [rdi+16],0
      jne refused
      cmp dword ptr [rip+@measure@],0
      jne refused
      mov eax,dword ptr [rip+@selected@]
      cmp eax,dword ptr [rip+@count@]
      jae refused
      lea r8,[rip+@shapes@]
      imul rcx,rax,0xd8
      add rcx,r8
      mov r10,0x0000525556415247
      mov rdx,0x00ffffffffffffff
      mov r9,qword ptr [rcx+0x70]
      and r9,rdx
      xor ebx,ebx
      cmp r9,r10
      sete bl
      mov r11d,dword ptr [rcx+0x38]
      xor edi,edi
    groups:
      cmp edi,eax
      je check_layer
      test r11d,r11d
      jle next_shape
      cmp dword ptr [r8+0x38],r11d
      jne next_shape
    check_layer:
      mov rcx,qword ptr [r8+0x70]
      and rcx,rdx
      mov r9d,ecx
      or r9d,0x20202020
      cmp r9d,0x736c7570
      je refused
      cmp rcx,r10
      sete r9b
      cmp r9b,bl
      jne refused
    next_shape:
      add r8,0xd8
      inc edi
      cmp edi,dword ptr [rip+@count@]
      jb groups
      call {BASE+TOGGLE:#x}
      lea eax,[rbx+0x47525601]
      jmp {BASE+RETURN:#x}
    refused:
      jmp {BASE+REFUSE:#x}
    """
    for i,k in enumerate(DATA):
        spec=spec.replace("@"+k+"@",hex(0x701ad200+i))
    asm=Ks(KS_ARCH_X86, KS_MODE_64)
    code=bytearray(asm.asm(spec,BASE+STUB)[0])
    cs=Cs(CS_ARCH_X86,CS_MODE_64); cs.detail=True
    for op in cs.disasm(bytes(code),BASE+STUB):
        if 0x701ad200<=op.disp<0x701ad200+len(DATA):
            target=list(DATA.values())[op.disp-0x701ad200]
            struct.pack_into('<i', code, op.address-BASE-STUB+op.disp_offset, BASE+target-op.address-op.size)
    assert STUB+len(code)<0x539e380
    assert b[off(STUB):off(STUB)+len(code)]==b'\xcc'*len(code)
    assert b[off(ENTRY):off(ENTRY)+6]==bytes.fromhex('0f852c010000')
    # Add an alternative dispatch only for the existing WM_COPYDATA branch.
    b[off(ENTRY):off(ENTRY)+6]=bytes.fromhex('0f85')+struct.pack('<i',STUB-ENTRY-6)
    b[off(STUB):off(STUB)+len(code)]=code
    e=next(e.struct for e in p.DIRECTORY_ENTRY_EXCEPTION if e.struct.BeginAddress==0x539e000)
    assert e.EndAddress==0x539e258
    struct.pack_into('<I',b,e.get_file_offset()+4,STUB+len(code))
    struct.pack_into('<I',b,p.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum'),
                     pefile.PE(data=b).generate_checksum())
    return bytes(b)
