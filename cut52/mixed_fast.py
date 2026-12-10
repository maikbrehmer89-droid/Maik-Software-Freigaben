def _combined_mixed_search(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles):
    """Use a verified complete layout before spending time on optional search."""
    from time import monotonic
    args=(jobs,sx,sy,ml,mr,mb,mt,gap)
    def score(p):
        return app._nest_candidate_score(p,jobs,sx,sy,ml,mr,mb,mt)
    def valid(p):
        return app._validate_nest_placements(p,*args,obstacles=obstacles,require_complete=True)[0]

    begin=monotonic()
    best=None
    tried=0
    full=False
    # For larger jobs give the useful compact baseline a head start, but
    # run at most two cheap attempts before handing tight jobs to the old path.
    strategies=(("long_side","compact"),("area","area_fit")) if len(jobs)>400 else (
        ("area","area_fit"),("long_side","short_side"),("width","group_compact"),
        ("area","compact"),("height","compact"))
    for order,heur in strategies:
        if best is not None and monotonic()-begin>=.55:
            break
        app._nest_ui_pulse()
        placed,complete=app._pack_maxrects(*args,obstacles=obstacles,
                                          order_strategy=order,refine=False,pack_heuristic=heur)
        tried+=1
        if not complete or not valid(placed):
            continue
        rec=(score(placed),placed,order,heur)
        if best is None or rec[0]<best[0]:
            best=rec
    # Geometrically tight or obstacle-heavy jobs still use the legacy search.
    if best is None:
        return None

    best_score,placed,order,heur=best
    # One optional contour pass, not repetitive re-insertion and re-polish of
    # a job already at full count. This limit never skips either validation.
    previous=getattr(app,"_nest_optimization_deadline",None)
    stop=begin+.42
    if monotonic()>=stop:
        app._last_nest_strategy=order+"/"+heur
        app._last_nest_candidates=tried
        return placed,True
    if previous is not None:stop=min(stop,previous)
    app._nest_optimization_deadline=stop
    try:
        # Only private copies can be altered by the optional optimizer.
        refined=app._contour_refine_placements([dict(p) for p in placed],sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
        if valid(refined) and score(refined)<best_score:
            placed=refined
            full=True
    except TimeoutError:
        pass
    finally:
        app._nest_optimization_deadline=previous
    app._last_nest_strategy=order+"/"+heur+(" + Kontur" if full else "")
    app._last_nest_candidates=tried
    return placed,True


def _combined_wrap_contour_packing(original):
    def pack(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=None):
        # Use a compact same-orientation candidate only if every part fits and
        # both normal and strict geometric validation accept it.
        try:
            candidate=_combined_contour_columns(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles)
        except Exception:
            candidate=None
        if candidate is not None:
            app._last_nest_strategy="identical/contour-columns"
            app._last_nest_candidates=1
            return candidate,True
        direction=getattr(getattr(app,"nesting_fill_direction",None),"get",lambda:"")()
        auto=direction=="Automatisch"
        groups=[]
        try:
            for d in (("Spalten füllen","Zeilen füllen") if auto else (direction,)):
                group=_combined_grouped_bands(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles,direction=d)
                if group is not None:groups.append(group)
        except Exception:
            # Optional strategy: if the inputs cannot be checked here, use
            # the established engine; never reuse an unchecked candidate.
            pass
        if groups:
            rank=lambda p:_combined_remainder_rank(p,sx,sy,ml,mr,mb,mt)
            group=max(groups,key=rank) if auto else groups[0]
            if not auto:
                app._last_nest_strategy="mixed/gruppierte Bänder"
                app._last_nest_candidates=1
                return group,True
            base,complete=app._pack_maxrects(jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles,
                                            order_strategy="area",refine=False,pack_heuristic="area_fit")
            area=(sx-ml-mr)*(sy-mb-mt)
            if not complete or rank(group)[0]+.02*area>=rank(base)[0]:
                app._last_nest_strategy="mixed/gruppierte Bänder (Auto)"
                app._last_nest_candidates=1+len(groups)
                return group,True
        extended=(401<=len(jobs)<=600 and not obstacles and
                  getattr(getattr(app,"rotation_policy",None),"get",lambda:"")()=="0° + 90°")
        if ((2<=len(jobs)<=400 or extended) and not bool(getattr(app,"_interactive_fast_nest",False))
                and app.nesting_quality.get()=="Power" and len({j["pi"] for j in jobs})>1):
            result=_combined_mixed_search(app,jobs,sx,sy,ml,mr,mb,mt,gap,list(obstacles or []))
            if result is not None:return result
        return original(app,jobs,sx,sy,ml,mr,mb,mt,gap,obstacles=obstacles)
    return pack

