import sys,math,marshal,types,time,random,statistics
from shapely import affinity
from shapely.geometry import box,Polygon
from scan import read,walk
def get(path):
    code=marshal.loads(read(path)['mm_original_main.bin'])
    cls=next(x for x in code.co_consts if isinstance(x,types.CodeType) and x.co_name=='App')
    return {c.co_name:c for c in cls.co_consts if isinstance(c,types.CodeType)}
o,n=(get(x) for x in sys.argv[1:])
assert all(o[k].co_code==n[k].co_code for k in ('canvas_press','canvas_drag','canvas_release')) if 'canvas_drag' in o else o['canvas_press'].co_code==n['canvas_press'].co_code
source=dict(Polygon=Polygon,affinity=affinity,math=math)
o=types.FunctionType(o['_manual_position_valid'],source)
n=types.FunctionType(n['_manual_position_valid'],source)
base=Polygon([(0,0),(90,0),(90,30),(38,30),(38,62),(0,62)])
geom=[(box(150,20,250,120),'cut'),(box(150,20,250,120),'duplicate')]
geom += [(box(390+(i%24)*90,180+(i//24)*120,421+(i%24)*90,210+(i//24)*120),'part') for i in range(240)]
geom += [(Polygon([(50,600),(300,600),(300,900),(50,900)],holes=[[(75,645),(275,645),(275,855),(75,855)]]),'cut')]
edges=(3000,1500,20,20,20,20)
gap=[7.5]
def fake():
    return types.SimpleNamespace(vals=lambda:(*edges,gap[0],8),_current_part_gap=lambda:gap[0],
        placements=[{'pi':0,'x':30,'y':30}],_part_drag=dict(index=0,base_geom=base,usable_geom=box(20,20,2980,1480),obstacles=list(geom)))
rng=random.Random(632)
points=[(20,20),(60,20),(150,20),(2980,1480),(2890,1400),(15,20),(90,810),(100,130)]
points += [(rng.uniform(20,2910),rng.uniform(20,1420)) for _ in range(130)]
rec=[]
for gap[0] in (0,7.5,10,15,35):
    a,b=fake(),fake()
    t=time.perf_counter();old=[o(a,0,x,y) for x,y in points];old_ms=(time.perf_counter()-t)*1000
    t=time.perf_counter();new=[n(b,0,x,y) for x,y in points];new_ms=(time.perf_counter()-t)*1000
    assert old==new,(gap[0],[(i,p) for i,p in enumerate(points) if old[i]!=new[i]])
    m=b._part_drag['_manual_view_index'];assert m[-1] is not None
    n(b,0,20,20);assert b._part_drag['_manual_view_index'] is m
    b._part_drag['obstacles']=list(b._part_drag['obstacles'])
    n(b,0,20,20);assert b._part_drag['_manual_view_index'] is not m
    assert any(old) and not all(old)
    rec.append((old_ms,new_ms))
    print('DRAG_GEOMETRY',gap[0],len(points),round(old_ms,2),round(new_ms,2),flush=True)
assert statistics.median(x[1] for x in rec)<.60*statistics.median(x[0] for x in rec)
