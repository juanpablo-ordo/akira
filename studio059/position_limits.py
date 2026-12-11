"""Layering guard using current broker records and durable ownership.
All potentially filled orders count toward the position limit."""
def check_layers(m,a,p,profile,orders,positions,intents,results,magic):
    oo=[o for o in orders if o.symbol==p.symbol];pp=[x for x in positions if x.symbol==p.symbol]
    if p.kind!="RUNNER" and len(oo)>=profile.max_pending:return {"code":"PENDING_CAP","count":len(oo),"limit":profile.max_pending}
    if len(oo)+len(pp)>=profile.max_positions:return {"code":"POTENTIAL_POSITION_CAP","positions":len(pp),"pending":len(oo),"limit":profile.max_positions}
    if not oo and not pp:return None
    hedging=getattr(m,"ACCOUNT_MARGIN_MODE_RETAIL_HEDGING",None)
    if hedging is None or getattr(a,"margin_mode",None)!=hedging:return {"code":"NETTING_LAYER_BLOCK"}
    confirmed={v["request"].get("comment"):v for k,v in intents.items() if results.get(k,{}).get("code")=="DEMO_BROKER_ACCEPTED"}
    buys=(m.ORDER_TYPE_BUY_LIMIT,m.ORDER_TYPE_BUY_STOP);sells=(m.ORDER_TYPE_SELL_LIMIT,m.ORDER_TYPE_SELL_STOP)
    for row,is_pos in [(x,True) for x in pp]+[(x,False) for x in oo]:
        rec=confirmed.get(getattr(row,"comment",None))
        if row.magic!=magic or not rec or rec["symbol"]!=p.symbol:return {"code":"UNOWNED_LAYER"}
        if is_pos:
            if row.type not in (m.POSITION_TYPE_BUY,m.POSITION_TYPE_SELL):return {"code":"LAYER_TYPE_UNKNOWN"}
            side=1 if row.type==m.POSITION_TYPE_BUY else -1
            deals=m.history_deals_get(position=getattr(row,"identifier",row.ticket))
            order=results[rec["id"]].get("order")
            if not deals or not order or any(d.entry not in (m.DEAL_ENTRY_IN,m.DEAL_ENTRY_OUT,m.DEAL_ENTRY_OUT_BY) for d in deals) or any(d.order!=order for d in deals if d.entry==m.DEAL_ENTRY_IN) or abs(sum(d.volume if d.entry==m.DEAL_ENTRY_IN else -d.volume for d in deals)-row.volume)>1e-7:return {"code":"MIXED_POSITION"}
        else:
            if row.type not in buys+sells:return {"code":"LAYER_TYPE_UNKNOWN"}
            side=1 if row.type in buys else -1
            if results[rec["id"]].get("order")!=row.ticket:return {"code":"UNOWNED_LAYER"}
        if side!=p.side:return {"code":"OPPOSING_EXPOSURE"}
        if rec.get("frame")== (p.frame or profile.frame):return {"code":"FRAME_ALREADY_EXPOSED"}
        if abs(row.price_open-p.entry)<abs(p.entry-p.stop)*.15:return {"code":"LAYER_ENTRY_TOO_CLOSE"}
    return None

