def _combined_wrap_contour_packing(original):
    """Keep the original optimizer, then try spending a short budget on open notches."""
    from marshal import loads
    from types import FunctionType
    stock=FunctionType(loads(__ORIGINAL_WRAPPER__),globals())(original)

    def pack(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=None):
        placed,complete=stock(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles)
        # Keep the existing fast paths and the rules of rest sheets / nested holes.
        # This pass improves a complete sheet; it never promises to rescue an incomplete job.
        if (not complete or obstacles or len(placed)<2 or len(placed)>72
                or len({q["pi"] for q in placed})<2):
            return placed,complete
        try:
            from math import isfinite
            from time import perf_counter
            from shapely.geometry import Polygon,box

            if gap<0 or not isfinite(gap):
                return placed,complete
            until=perf_counter()+0.045
            eps=1e-6
            work=[dict(q) for q in placed]
            right="rechts" in app.start_corner.get()
            top="oben" in app.start_corner.get()
            sizes=[float(q["w"])*float(q["h"]) for q in work]
            big=max(sizes)
            small={i for i,a in enumerate(sizes) if a<=big*.42}
            if not small:
                return placed,complete
            shape_cache={}
            host_cache={}
            def base(i):
                q=work[i]
                angle=app._norm_nest_angle(app._placement_angle(q))
                k=(int(q["pi"]),angle)
                if k not in shape_cache:
                    shape_cache[k]=app._part_angle_geometry(app.parts[k[0]],angle)
                return shape_cache[k]
            def anchors(i,g):
                q=work[i];key=(int(q["pi"]),app._norm_nest_angle(app._placement_angle(q)))
                if key not in host_cache:
                    outer=Polygon(g.exterior)
                    x,y,r,t=outer.bounds
                    diff=box(x,y,r,t).difference(outer)
                    components=[diff] if diff.geom_type=="Polygon" else getattr(diff,"geoms",())
                    host_cache[key]=[c.bounds for c in components if c.geom_type=="Polygon" and not c.is_empty
                                     and c.area>2. and c.boundary.intersects(box(x,y,r,t).boundary)
                                     and c.bounds[2]-c.bounds[0]>=1. and c.bounds[3]-c.bounds[1]>=1.]
                return host_cache[key]

            pockets=[]
            for i,q in enumerate(work):
                if i in small or q.get("hole_parent") is not None:
                    continue
                g=base(i)
                if g is None or g.geom_type!="Polygon" or not g.is_valid:
                    continue
                for a,b,c,d in anchors(i,g):
                    pockets.append((q["x"]+a,q["y"]+b,q["x"]+c,q["y"]+d,i))
            if not pockets or perf_counter()>=until:
                return placed,complete
            pockets.sort(key=lambda p:((-p[2] if right else p[0]),(-p[3] if top else p[1])))
            # Cache placed geometry once; update a single entry after each accepted move.
            geom=[app._placement_contour_geometry(q) for q in work]
            if any(g is None or g.is_empty or not g.is_valid for g in geom):
                return placed,complete
            bounds=[g.bounds for g in geom]
            def extent():
                return (sx-mr-min(b[0] for b in bounds)) if right else (max(b[2] for b in bounds)-ml)
            old_extent=extent()
            old_size_order=sorted(small,key=lambda i:(bounds[i][0] if right else -bounds[i][2],-sizes[i],i))
            moves=0;limit=0
            padding=gap+eps*8
            used=set()
            archetypes={}
            def slots(i):
                q=work[i];pi=int(q["pi"]);part=app.parts[pi]
                orig=app._norm_nest_angle(app._placement_angle(q))
                cache_key=(pi,orig)
                if cache_key in archetypes:
                    return archetypes[cache_key]
                permitted={app._norm_nest_angle(a) for a in app._part_angle_options(part)}
                angles=tuple(dict.fromkeys([orig]+[a for a in (0.,90.,180.,270.) if a in permitted]))
                dims=[(angle,*app._part_angle_size(part,angle)) for angle in angles]
                # Score all trial anchors once per type. Exact geometry is generated
                # only for the leading anchors which we actually inspect.
                entries=[]
                for pocket_id,(a,b,c,d,host) in enumerate(pockets):
                    for angle,w,h in dims:
                        if w>c-a+eps or h>d-b+eps:
                            continue
                        xvals=tuple(dict.fromkeys(max(a,min(v,c-w)) for v in (a,a+padding,(a+c-w)/2,c-w-padding,c-w)))
                        yvals=tuple(dict.fromkeys(max(b,min(v,d-h)) for v in (b,b+padding,(b+d-h)/2,d-h-padding,d-h)))
                        for x in xvals:
                            if x<ml-eps or x+w>sx-mr+eps:continue
                            for y in yvals:
                                if y<mb-eps or y+h>sy-mt+eps:continue
                                score=(-x if right else x+w,-y if top else y,angle!=orig)
                                entries.append((score,pocket_id,host,x,y,w,h,angle))
                entries.sort()
                result=[(entry,None) for entry in entries[:600]]
                archetypes[cache_key]=result
                return result

            for i in old_size_order:
                if perf_counter()>=until or limit>=2500:
                    break
                q=work[i]
                if q.get("hole_parent") is not None:
                    continue
                before=bounds[i][0 if right else 2]
                variants=slots(i)
                for k,entry_memo in enumerate(variants):
                    if (k&15)==0 and (perf_counter()>=until or limit>=2500):
                        break
                    entry,memo=entry_memo
                    score,pid,host,x,y,w,h,angle=entry
                    if x<=before+eps if right else x+w>=before-eps:
                        break
                    if pid in used or memo is False:
                        continue
                    cand=dict(q,x=x,y=y,w=w,h=h,angle=angle,rot=abs(angle-90.)<eps)
                    if memo is None:
                        limit+=1
                        poly=app._placement_contour_geometry(cand)
                        if (poly is None or poly.is_empty or not poly.is_valid or
                                poly.intersection(geom[host]).area>1e-8 or poly.distance(geom[host])+eps<gap):
                            variants[k]=(entry,False)
                            continue
                        variants[k]=(entry,poly)
                    else:
                        poly=memo
                    clear=True
                    for j,(l,b,r,t) in enumerate(bounds):
                        if j==i or j==host or x+w+padding<l or r+padding<x or y+h+padding<b or t+padding<y:
                            continue
                        if poly.intersection(geom[j]).area>1e-8 or poly.distance(geom[j])+eps<gap:
                            clear=False
                            break
                    if clear:
                        work[i]=cand;geom[i]=poly;bounds[i]=poly.bounds
                        used.add(pid);moves+=1
                        break
            if (moves and extent()<old_extent-0.1 and
                    app._validate_nest_placements(work,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles,True)[0]):
                app._last_nest_strategy=str(getattr(app,"_last_nest_strategy",""))+" / offene Aussparungen"
                app._pocket_gain_mm=old_extent-extent()
                return work,True
        except (ArithmeticError,AttributeError,RuntimeError,ValueError,TypeError):
            # Leave the validated previous layout untouched on unsupported geometry.
            pass
        except Exception:
            # GEOS can reject a topology that reaches us from an import.
            pass
        return placed,complete
    return pack
