"""Conservative account exposure accounting with actual broker P/L calculations."""
import math
def exposure(m,orders,positions,commission,slip,known_symbols,costs=None,fx=None):
    total=0.0; by_symbol={};costs=costs or {}
    for row,is_position in [(p,True) for p in positions]+[(o,False) for o in orders]:
        symbol=row.symbol
        if symbol not in known_symbols or row.sl<=0:
            raise ValueError("Exposición ajena o sin SL verificable")
        info=m.symbol_info(symbol)
        if info is None or not math.isfinite(info.point) or info.point<=0:raise ValueError("Contrato no disponible")
        if is_position:
            side=1 if row.type==m.POSITION_TYPE_BUY else -1
            volume=row.volume
        else:
            buys=(m.ORDER_TYPE_BUY_LIMIT,m.ORDER_TYPE_BUY_STOP)
            sells=(m.ORDER_TYPE_SELL_LIMIT,m.ORDER_TYPE_SELL_STOP)
            if row.type not in buys+sells:raise ValueError("Tipo de orden no admitido")
            side=1 if row.type in buys else -1
            volume=row.volume_current
        entry=row.price_open;sl=row.sl-side*slip*info.point
        if not is_position and row.type in (m.ORDER_TYPE_BUY_STOP,m.ORDER_TYPE_SELL_STOP):entry+=side*slip*info.point
        if not all(math.isfinite(x) and x>0 for x in (entry,sl,volume)):raise ValueError("Exposición inválida")
        value=m.order_calc_profit(m.ORDER_TYPE_BUY if side==1 else m.ORDER_TYPE_SELL,symbol,volume,entry,sl)
        if value is None or not math.isfinite(value):raise ValueError("Riesgo no calculable")
        if is_position:
            mark=getattr(row,"price_current",None)
            if mark is not None:
                if not math.isfinite(mark) or mark<=0:raise ValueError("Precio de posición inválido")
                giveback=m.order_calc_profit(m.ORDER_TYPE_BUY if side==1 else m.ORDER_TYPE_SELL,symbol,volume,mark,sl)
                if giveback is None or not math.isfinite(giveback):raise ValueError("Riesgo desde patrimonio no calculable")
                value=min(value,giveback)
        if fx is not None:value=fx.signed(value)
        risk=max(0,-value+costs.get(symbol,commission)*volume)
        total+=risk;by_symbol[symbol]=by_symbol.get(symbol,0)+risk
    return total,by_symbol

