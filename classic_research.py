"""Integrations for the classic desktop. No access to order submission."""
import re
from datetime import datetime, timezone


def headline_topic(message):
    q = message.casefold()
    if not any(term in q for term in ('hoy', 'ahora', 'actual', 'notici', 'recient', 'últim', 'analiz', 'investig')):
        return None
    topics = []
    for pattern, topic in ((r'\b(?:btc\w*|bitcoin|cripto)\b', 'bitcoin'),
                           (r'\b(?:xau\w*|oro|gold)\b', '"gold price"'),
                           (r'\b(?:fed|fomc|tasas)\b', '"Federal Reserve"')):
        if re.search(pattern, q):
            topics.append(topic)
    return ' OR '.join(topics) or None


def headlines(topic):
    from studio059.current_news import public_news
    rows = []
    for item in public_news(topic):
        stamp = item.get('published') or item.get('indexed_at')
        when = datetime.fromtimestamp(stamp, timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        rows.append({'title': item['title'], 'url': item['url'],
                     'text': f"Titular público · {when} · {item['title']}",
                     'read_status': 'headline', 'published': stamp})
    return {'results': rows}


def inspect_symbol(api, symbol, now):
    from market_cache import MarketCache
    from movement import movement, event_message
    if not isinstance(symbol, str) or not re.fullmatch(r'[A-Za-z0-9._#+-]{1,32}', symbol):
        return {'ok': False, 'error': 'Nombre de símbolo MT5 inválido.'}
    info = api.symbol_info(symbol)
    if info is None or not getattr(info, 'visible', False):
        return {'ok': False, 'error': 'Seleccioná el símbolo exacto en Observación del mercado de MT5.'}
    data = api.copy_rates_from_pos(symbol, api.TIMEFRAME_M5, 1, 14)
    tick = api.symbol_info_tick(symbol)
    signal = movement(MarketCache.bars(data), now) if data is not None else None
    if not signal or tick is None or not 0 <= now-tick.time <= 60 or not 0 < tick.bid <= tick.ask:
        return {'ok': False, 'error': 'Faltan velas M5 continuas y cerradas o una cotización reciente de MT5.'}
    from fx_markets import confirm_contract
    return {'ok': True, 'eligible_fx': confirm_contract(info,symbol), 'detail': f'{symbol} · {event_message(now)}{signal.description()} '
            f'Spread observado: {tick.ask-tick.bid:g}. Consulta de solo lectura.'}
