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
    # Preserve every angle per attempt; release a fully validated first
    # plan rather than launch another expensive heuristic after the budget.
    free=(app.rotation_policy.get()=="Automatisch frei (1°)")
    budget=.32 if free else .55
    for order,heur in strategies:
        if best is not None and monotonic()-begin>=budget:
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
    stop=begin+(.32 if free else .42)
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
