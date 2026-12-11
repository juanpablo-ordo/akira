"""Classify explicit MT5 replies; unknown codes remain uncertain."""
def classify(api,result):
    if result is None:return "UNKNOWN"
    rc=result.retcode;order=int(result.order);deal=int(result.deal)
    accepted={getattr(api,k,None) for k in ("TRADE_RETCODE_DONE","TRADE_RETCODE_PLACED","TRADE_RETCODE_DONE_PARTIAL")}-{None}
    # Explicit terminal rejections only, with no returned order or deal.
    rejected={getattr(api,"TRADE_RETCODE_"+k,None) for k in (
        "REJECT","INVALID","INVALID_VOLUME","INVALID_PRICE","INVALID_STOPS","TRADE_DISABLED",
        "MARKET_CLOSED","NO_MONEY","INVALID_EXPIRATION","INVALID_FILL","INVALID_ORDER",
        "LIMIT_ORDERS","LIMIT_VOLUME","LONG_ONLY","SHORT_ONLY","CLOSE_ONLY",
        "PRICE_CHANGED","PRICE_OFF","REQUOTE","ONLY_REAL","CLIENT_DISABLES_AT","SERVER_DISABLES_AT"
    )}-{None}
    if rc in accepted and (order or deal):return "ACCEPTED"
    if rc in rejected and not order and not deal:return "REJECTED"
    return "UNKNOWN"

def mutation_outcome(api,result,partial=False):
    """SLTP/REMOVE DONE may legally omit a new order/deal; partial closes must show a deal."""
    if result is None:return "UNKNOWN"
    if partial:
        if result.retcode in {getattr(api,"TRADE_RETCODE_DONE",-1),getattr(api,"TRADE_RETCODE_DONE_PARTIAL",-2)} and getattr(result,"deal",0):return "ACCEPTED"
    elif result.retcode==api.TRADE_RETCODE_DONE:return "ACCEPTED"
    return "REJECTED" if classify(api,result)=="REJECTED" else "UNKNOWN"

