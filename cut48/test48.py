"""Synthetic application-level tests. No machine connection or real customer files in CI.""" 
from pathlib import Path
import ctypes, hashlib, marshal, os, re, sys, tempfile, types, zlib, zipfile, struct
from inspect_members import read
stored=read(sys.argv[1])
restored=sys.argv[2]=='restored'
def make_fixture(i, copies):
    # Three independent files all use local L1. Programs differ in size and pulses.
    w,h=28+5*i,17+2*i
    commands=[]
    for j in range(i):
        x,y=4+3*j,6+j
        commands.extend((f'G0X{x}Y{y}', f'G1X{x}Y{y}M04M14','M05M15'))
    commands.extend((f'G0X{w-3}Y-3',f'G1X{w-3}Y0M04M14','G42',f'G1X{w}Y0',
                     f'G1X{w}Y{h}',f'G1X0Y{h}','G1X0Y0',f'G1X{w-3}Y0',
                     f'G1X{w-3}Y-3M05M15','G40'))
    rows=['%','N10G29X2000Y1000P1H1']
    rows.extend(f'N{15+5*j}G52X{20+100*j}Y25L1' for j in range(copies))
    rows.extend((f'N{15+5*copies}G99',f'N1000G28X{w}Y{h}L1P1(TEST_{i})'))
    rows.extend(f'N{1005+5*j}{cmd}' for j,cmd in enumerate(commands))
    rows.extend((f'N{1005+5*len(commands)}G98','&'))
    return '\n'.join(rows)+'\n',commands

class CaseError(Exception): pass
var=lambda k:types.SimpleNamespace(get=lambda:k)

with tempfile.TemporaryDirectory(prefix='offline-quality-') as name:
    sandbox=Path(name)
    os.environ['LOCALAPPDATA']=str(sandbox)
    sys._MEIPASS=str(sandbox)
    sys.path.insert(0,name)
    for k,b in stored.items():
        if k.startswith('mm_integrated_updates\\') or k=='mm_original_main.bin':
            p=sandbox.joinpath(*k.split('\\'))
            p.parent.mkdir(parents=True,exist_ok=True)
            p.write_bytes(b)
    if os.name!='nt':
        ctypes.WinDLL=lambda *args:types.SimpleNamespace()
        ctypes.WINFUNCTYPE=ctypes.CFUNCTYPE
    old=types.ModuleType('export_qa_released')
    old.__file__=str(sandbox/'export_qa.py')
    sys.modules[old.__name__]=old
    exec(marshal.loads(stored['mm_original_main.bin']),old.__dict__)
    from mm_integrated_updates.mm_export_detour_bridge import install_export_fallback
    app=old.App.__new__(old.App)
    result=sandbox/'OFFLINE_TEST_ONLY.LCC'
    old.messagebox=types.SimpleNamespace(askyesno=lambda *a,**k:True,showinfo=lambda *a,**k:None,
          showerror=lambda *a,**k: (_ for _ in ()).throw(CaseError(a)))
    old.filedialog=types.SimpleNamespace(asksaveasfilename=lambda *a,**k:str(result))
    for k,v in dict(sequence='zeilenweise',plate_engrave_enabled=False,plate_engrave_text='',
                    nesting_quality='Power',rotation_policy='Nur 0°',inner_nesting=False,
                    lcc_gravure_x_size='4').items():setattr(app,k,var(v))
    app.active_rest_id=None
    app.pending_plate_id='OFFLINE_QA'
    app.force_plate_engrave_once=False
    app.local_data_dir=sandbox
    app.get_all_pulse_marks=lambda:[]
    app.get_all_lcc_pulse_marks=lambda:[]
    app.get_laser_start=lambda:(0.,0.)
    app.plate_engraving_paths=lambda **k:None
    app._plate_engrave_values=lambda *a:None
    app.get_thickness=lambda *a:3.
    app.vals=lambda:(2000,1000,10,10,10,10,10,0)
    app._report_event=lambda *a:None
    app.parts=[];app.placements=[]
    spec=[]
    k=0
    for i,qty in enumerate((2,3,4),1):
        p=sandbox/f'offline_fixture_{i}.LCC'
        source,commands=make_fixture(i,qty)
        p.write_text(source)
        item=old.parse_lcc_parts(p)
        assert len(item)==1 and item[0].qty==qty and len(item[0].lcc_pulse_marks)==i
        spec.append((p,hashlib.sha256(p.read_bytes()).digest(),commands,qty,i))
        app.parts.extend(item)
        for j in range(qty):
            w,h=item[0].size(False)
            app.placements.append(dict(pi=i-1,copy=j+1,x=20+140*k,y=60,w=w,h=h,angle=0.,rot=False))
            k+=1
    calls=[]
    validate=old.validate_lcc_lines
    repeat=old.audit_lcc_repeated_paths
    def track_validate(*a,**k):
        calls.append("structure")
        return validate(*a,**k)
    def track_repeat(*a,**k):
        calls.append("repeated")
        return repeat(*a,**k)
    old.validate_lcc_lines=track_validate
    old.audit_lcc_repeated_paths=track_repeat
    app.export()
    initial=result.read_bytes()
    assert {"structure","repeated"} <= set(calls), calls
    assert len(old.parse_lcc_parts(result))==3
    for i,x in enumerate((300,20,500,630,760,890,1020,1150,1280)):
        app.placements[i]['x']=x
    if not restored:
        try:
            app.export()
        except (CaseError,ValueError) as exc:
            assert 'kein freier Umweg' in str(exc), exc
            assert result.read_bytes()==initial
            print('PASS: exact 1.3.47 reproduced Eilweg export failure.')
            sys.exit(0)
        raise AssertionError("Expected old gate")
    calls.clear()
    app.export()
    assert {"structure","repeated"} <= set(calls), calls
    assert result.read_bytes()!=initial
    motions=lambda p:[re.sub(r'^N\d+','',line.strip()) for line in p.body_lines]
    for part,(source,digest,ops,qty,pulses) in zip(old.parse_lcc_parts(result),spec,strict=True):
        assert part.qty==qty and len(part.lcc_pulse_marks)==pulses
        assert motions(part)==ops
        assert hashlib.sha256(source.read_bytes()).digest()==digest
    assert not re.search(r'Z[+-]?(?:\d|\.)',result.read_text())
    actual=[float(x) for x in re.findall(r'G52X([\d.-]+)Y',result.read_text())]
    expected=[app._lcc_g52_xy(app.parts[p["pi"]],p)[0] for p in app.placements]
    assert actual==[round(x,3) for x in expected], (actual,expected)
    good=result.read_bytes()
    header=result.read_text().split("G28",1)[0]
    assert not re.search(r"^N\d+G0",header,re.MULTILINE), header
    def reject(*a,**k):
        raise ValueError('QA: Strukturprüfung lehnt absichtlich ab')
    old.validate_lcc_lines=reject
    try:
        app.export()
    except (CaseError,ValueError) as exc:
        assert 'Strukturprüfung lehnt' in str(exc), exc
        assert result.read_bytes()==good
    else:
        raise AssertionError("Structural rejection should preserve previous file")
    print('PASS: formerly blocked job saves without new moves; positions, 20 pulse operations and all machining blocks remain unchanged.')
    print('PASS: structural and repeat-path audits still run; forced structural reject leaves existing file intact.')
