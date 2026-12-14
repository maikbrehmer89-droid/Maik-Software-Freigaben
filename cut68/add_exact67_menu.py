"""Reproducible, hash-locked offline QA change for the authorized CAD editor.
No release/installer mutation. Only the existing canvas popup is changed.
"""
import hashlib,struct,sys
from pathlib import Path
import pefile
from capstone import Cs,CS_ARCH_X86,CS_MODE_64
from keystone import Ks,KS_ARCH_X86,KS_MODE_64

EXPECTED='fbbd99971863b76e85502dd674a7bd1bcbc361100547d844f50cb5be53b68013'
BASE=0x140000000
CAVE=0x8e4b6
CODE=CAVE+0x40
LIMIT=0x8e600
CANVAS_PROC=(0x4bc20,0x50049,0xb9bd0)
OLD_SITES={
    0x4dfe3:bytes.fromhex('85c0785d8905e3f10600'),
    0x4e169:bytes.fromhex('895de0897de4'),
    0x4e1b3:bytes.fromhex('83c6ff83fe07'),
}
def make(orig:bytes)->bytes:
    if hashlib.sha256(orig).hexdigest()!=EXPECTED:
        raise ValueError('Not the exact verified native editor for CAD Designer 1.3.67')
    pe=pefile.PE(data=orig)
    blob=bytearray(orig)
    asm=Ks(KS_ARCH_X86,KS_MODE_64)
    cs=Cs(CS_ARCH_X86,CS_MODE_64); cs.detail=True
    def off(rva):return pe.get_offset_from_rva(rva)
    def assemble(s,pos): return bytes(asm.asm(s,BASE+pos)[0])
    def branch(site,target,width):
        data=assemble(f'jmp {BASE+target:#x}',site)
        if len(data)>width: raise ValueError('Invalid branch width')
        return data+b'\x90'*(width-len(data))
    # Process restored by the original frame epilogue. r13 is nonvolatile
    # and otherwise unused by this exact popup route from entry to exit.
    source=f"""
      mov r13d,eax
      test eax,eax
      js no_hit
      mov dword ptr [rip+0x1234aaa1],eax
      call {BASE+0x9490:#x}
    no_hit:
      jmp {BASE+0x4e044:#x}
    append_item:
      mov rcx,r14
      xor edx,edx
      cmp dword ptr [rip+0x1234aaa2],0
      sete dl
      mov r8d,4096
      lea r9,[rip+0x1234aaa3]
      call r12
      mov dword ptr [rbp-0x20],ebx
      mov dword ptr [rbp-0x1c],edi
      jmp {BASE+0x4e16f:#x}
    dispatch:
      cmp esi,4096
      jne old_menu
      call {BASE+0x18ea0:#x}
      jmp {BASE+0x4bfad:#x}
    old_menu:
      add esi,-1
      cmp esi,7
      ja skip_legacy
      test r13d,r13d
      js dispatch_legacy
      mov r10,rdi
      lea rdi,[rip+0x1234aaa4]
      xor eax,eax
      mov ecx,4096
      rep stosq
      mov rdi,r10
      mov dword ptr [rip+0x1234aaa5],0
      call {BASE+0x9490:#x}
    dispatch_legacy:
      jmp {BASE+0x4e1bf:#x}
    skip_legacy:
      jmp {BASE+0x4bfad:#x}
    """
    new=bytearray(assemble(source,CODE))
    ins=list(cs.disasm(bytes(new),BASE+CODE))
    append_site=next(i.address-BASE for i in ins if i.mnemonic=='mov' and i.op_str=='rcx, r14')
    dispatch_site=next(i.address-BASE for i in ins if i.mnemonic=='cmp' and i.op_str=='esi, 0x1000')
    label=CODE+len(new)
    fixups={0x1234aaa1:0xbd1d0,0x1234aaa2:0x10bd2e4,0x1234aaa3:label,0x1234aaa4:0x1fbe400,0x1234aaa5:0x1fbe3fc}
    seen=set()
    for i in ins:
        if i.disp not in fixups:continue
        if i.disp in seen or i.disp_size!=4:raise ValueError('Unexpected fixup')
        seen.add(i.disp)
        struct.pack_into('<i',new,i.address-(BASE+CODE)+i.disp_offset,BASE+fixups[i.disp]-(i.address+i.size))
    if seen!=fixups.keys():raise ValueError('Missing fixup')
    new+='Bereinigen…\0'.encode('utf-16le')
    if CODE+len(new)>LIMIT:raise ValueError('Too little mapped code padding')
    section=pe.sections[0]
    assert section.Name.rstrip(b'\0')==b'.text' and section.VirtualAddress+section.Misc_VirtualSize==CAVE
    for where,target in zip(OLD_SITES,(CODE,append_site,dispatch_site)):
        guard=OLD_SITES[where]
        pos=off(where)
        assert blob[pos:pos+len(guard)]==guard
        blob[pos:pos+len(guard)]=branch(where,target,len(guard))
    padding=b'\x90'*(CODE-CAVE)
    block=padding+new
    start=off(CAVE)
    assert blob[start:start+len(block)]==b'\xcc'*len(block)
    blob[start:start+len(block)]=block
    struct.pack_into('<I',blob,section.get_file_offset()+8,CAVE+len(block)-section.VirtualAddress)
    # The out-of-line block uses the unchanged canvas frame; match its
    # unwind info and have no reachable PC within the unwind prolog length.
    d=pe.OPTIONAL_HEADER.DATA_DIRECTORY[3]
    pdata=next(s for s in pe.sections if s.Name.rstrip(b'\0')==b'.pdata')
    assert d.VirtualAddress==pdata.VirtualAddress and d.Size==pdata.Misc_VirtualSize
    assert CANVAS_PROC in {(e.struct.BeginAddress,e.struct.EndAddress,e.struct.UnwindData) for e in pe.DIRECTORY_ENTRY_EXCEPTION}
    assert pe.DIRECTORY_ENTRY_EXCEPTION[-1].struct.EndAddress<CAVE and d.Size+12<=pdata.SizeOfRawData
    loc=off(d.VirtualAddress)+d.Size
    assert blob[loc:loc+12]==bytes(12)
    struct.pack_into('<III',blob,loc,CAVE,CAVE+len(block),CANVAS_PROC[2])
    struct.pack_into('<I',blob,pdata.get_file_offset()+8,d.Size+12)
    struct.pack_into('<I',blob,d.get_file_offset()+4,d.Size+12)
    updated=pefile.PE(data=bytes(blob))
    # Native package has no Authenticode table; leave all data and imports unchanged.
    assert updated.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size==0
    check=updated.generate_checksum()
    struct.pack_into('<I',blob,updated.OPTIONAL_HEADER.get_field_absolute_offset('CheckSum'),check)
    return bytes(blob)
if __name__=='__main__':
    source,dest=map(Path,sys.argv[1:])
    if dest.exists():raise FileExistsError(dest)
    data=make(source.read_bytes())
    with dest.open('xb') as f:f.write(data)
    print(hashlib.sha256(data).hexdigest(),len(data))
