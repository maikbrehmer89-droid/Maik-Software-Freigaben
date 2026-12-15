"""Hash-targeted Langloch integration. Reuses the native createAt/undo path."""
from hashlib import sha256
from pathlib import Path
import struct
import pefile
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
from keystone import Ks,KS_ARCH_X86,KS_MODE_64
BASE=0x140000000
EXPECTED='3e9772964009d352d64853e19f254f9990776b285bfa392d44489e1340309033'
WND=0x4bcae
PARAM=0xfad3
GUARD_W=bytes.fromhex('488b05e3261f01')
GUARD_P=bytes.fromhex('488d4da0488d55a84c8d45b04c8d4db8e828e6ffff')
NATIVE=0xfa90
VARS=dict(parent=0x123e398,count=0x10bd2e4,tool=0x123e3b8,rot=0x26a64fc,
          reference=0x26a65b0,stage=0x26a65b4,dragstart=0x26a65d8,
          measure=0x346e610,window=0x123e3c8)
# The target of 'rot' is the native slot orientation. Other tool state is
# deliberately preserved, and placement is refused outside idle/slot mode.
def make(orig):
    if sha256(orig).hexdigest()!=EXPECTED:raise ValueError('Wrong 1.3.68 native base')
    p=pefile.PE(data=orig); a=Ks(KS_ARCH_X86,KS_MODE_64)
    cs=Cs(CS_ARCH_X86,CS_MODE_64);cs.detail=True
    blob=bytearray(orig)
    ph=p.OPTIONAL_HEADER
    sa,fa=ph.SectionAlignment,ph.FileAlignment
    def align(x,b):return (x+b-1)//b*b
    rva=align(ph.SizeOfImage,sa)
    location=align(len(blob),fa)
    off=p.get_offset_from_rva
    def assemble(s,pos):
        for i,k in enumerate(VARS):s=s.replace('@'+k+'@',hex(0x701ad100+i))
        data=bytearray(a.asm(s,BASE+pos)[0])
        for ins in cs.disasm(bytes(data),BASE+pos):
            if 0x701ad100<=ins.disp<0x701ad100+len(VARS):
                addr=list(VARS.values())[ins.disp-0x701ad100]
                struct.pack_into('<i',data,ins.address-BASE-pos+ins.disp_offset,BASE+addr-ins.address-ins.size)
        return data
    # Keep both stubs at least one original prologue length from their
    # unwind records. No extra pushes or stack adjustment in the stubs.
    w=rva+0x100
    n=rva+0x400
    wnd=assemble(f"""
      cmp r14d,0x4a
      jne other
      test rdi,rdi
      jz other
      cmp qword ptr [rdi],0x534c5431
      jne other
      mov rax,qword ptr [rip+@parent@]
      test rax,rax
      jz refused
      cmp rax,rbx
      jne refused
      cmp rsi,qword ptr [rip+@window@]
      jne refused
      cmp dword ptr [rdi+8],40
      jne refused
      mov rdi,qword ptr [rdi+16]
      test rdi,rdi
      jz refused
      cmp dword ptr [rdi+32],1
      jne refused
      cmp dword ptr [rdi+36],1
      ja refused
      mov rax,qword ptr [rdi]
      cmp rax,999999000
      jg refused
      cmp rax,-999999000
      jl refused
      mov rax,qword ptr [rdi+8]
      cmp rax,999999000
      jg refused
      cmp rax,-999999000
      jl refused
      mov rax,qword ptr [rdi+24]
      test rax,rax
      jle refused
      cmp qword ptr [rdi+16],rax
      jle refused
      cmp qword ptr [rdi+16],999999000
      jg refused
      cmp dword ptr [rip+@measure@],0
      jne refused
      cmp byte ptr [rip+@dragstart@],0
      jne refused
      cmp dword ptr [rip+@reference@],0
      jne refused
      cmp dword ptr [rip+@stage@],0
      jne refused
      mov eax,dword ptr [rip+@tool@]
      test eax,eax
      jz idle
      cmp eax,5
      jne refused
    idle:
      mov ebx,dword ptr [rip+@count@]
      cmp ebx,0x8000
      jae refused
      mov dword ptr [rip+@tool@],5
      mov eax,dword ptr [rdi+36]
      mov dword ptr [rip+@rot@],eax
      mov r9,rdi
      mov r8d,2
      xorpd xmm0,xmm0
      xorpd xmm1,xmm1
      call {BASE+NATIVE:#x}
      inc ebx
      cmp ebx,dword ptr [rip+@count@]
      jne refused
      mov eax,0x534c5401
      jmp {BASE+0x4bc7c:#x}
    refused:
      jmp {BASE+0x4bc7a:#x}
    other:
      mov rax,qword ptr [rip+@parent@]
      jmp {BASE+WND+len(GUARD_W):#x}
    """,w)
    pars=assemble(f"""
      cmp esi,2
      je from_packet
      lea rcx,[rbp-0x60]
      lea rdx,[rbp-0x58]
      lea r8,[rbp-0x50]
      lea r9,[rbp-0x48]
      call {BASE+0xe110:#x}
      jmp {BASE+PARAM+len(GUARD_P):#x}
    from_packet:
      mov eax,1000
      cvtsi2sd xmm0,eax
      cvtsi2sd xmm1,qword ptr [r9+16]
      divsd xmm1,xmm0
      movsd qword ptr [rbp-0x60],xmm1
      cvtsi2sd xmm1,qword ptr [r9+24]
      divsd xmm1,xmm0
      movsd qword ptr [rbp-0x58],xmm1
      cvtsi2sd xmm1,qword ptr [r9]
      divsd xmm1,xmm0
      movsd qword ptr [rbp-0x50],xmm1
      cvtsi2sd xmm1,qword ptr [r9+8]
      divsd xmm1,xmm0
      movsd qword ptr [rbp-0x48],xmm1
      mov esi,1
      jmp {BASE+PARAM+len(GUARD_P):#x}
    """,n)
    assert w+len(wnd)<n-0x80
    for where,target,guard in [(WND,w,GUARD_W),(PARAM,n,GUARD_P)]:
        pos=off(where)
        assert blob[pos:pos+len(guard)]==guard
        blob[pos:pos+len(guard)]=b'\xe9'+struct.pack('<i',target-where-5)+b'\x90'*(len(guard)-5)
    body=b'\xcc'*0x100+wnd
    body+=b'\xcc'*(n-rva-len(body))+pars
    # New RX section, original sections and all other application data intact.
    section_off=p.sections[-1].get_file_offset()+40
    assert section_off+40<=ph.SizeOfHeaders and blob[section_off:section_off+40]==bytes(40)
    raw=align(len(body),fa)
    struct.pack_into('<8sIIIIIIHHI',blob,section_off,b'.slots',len(body),rva,raw,location,0,0,0,0,0x60000020)
    struct.pack_into('<H',blob,p.FILE_HEADER.get_field_absolute_offset('NumberOfSections'),len(p.sections)+1)
    struct.pack_into('<I',blob,ph.get_field_absolute_offset('SizeOfImage'),align(rva+len(body),sa))
    struct.pack_into('<I',blob,ph.get_field_absolute_offset('SizeOfCode'),ph.SizeOfCode+raw)
    blob.extend(bytes(location-len(blob)));blob.extend(body);blob.extend(bytes(raw-len(body)))
    d=ph.DATA_DIRECTORY[3]
    pdata=next(s for s in p.sections if s.Name.startswith(b'.pdata'))
    assert d.Size==pdata.Misc_VirtualSize and d.Size+24<=pdata.SizeOfRawData
    loc=off(d.VirtualAddress)+d.Size
    assert blob[loc:loc+24]==bytes(24)
    stack={e.struct.BeginAddress:e.struct.UnwindData for e in p.DIRECTORY_ENTRY_EXCEPTION}
    struct.pack_into('<IIIIII',blob,loc,rva,w+len(wnd),stack[0x4bc20],n-0x80,n+len(pars),stack[NATIVE])
    struct.pack_into('<I',blob,pdata.get_file_offset()+8,d.Size+24)
    struct.pack_into('<I',blob,d.get_file_offset()+4,d.Size+24)
    chk=pefile.PE(data=blob).generate_checksum()
    struct.pack_into('<I',blob,ph.get_field_absolute_offset('CheckSum'),chk)
    return bytes(blob)
if __name__=='__main__':
    import sys
    src,dest=map(Path,sys.argv[1:])
    with dest.open('xb') as f:f.write(make(src.read_bytes()))
