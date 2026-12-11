"""Small deterministic command registry: explicit user input, no model-generated actions."""
import re,unicodedata
def parse(text):
    q="".join(c for c in unicodedata.normalize("NFKD",text.casefold()) if not unicodedata.combining(c))
    q=re.sub(r"[^a-z0-9 ]"," ",q);q=" ".join(q.split())
    btc=bool(re.search(r"\b(btc|bitcoin|btcusdm)\b",q));gold=bool(re.search(r"\b(oro|xau|xauusd|xauusdm|gold)\b",q))
    symbol=None if btc==gold else "BTCUSDm" if btc else "XAUUSDm"
    if q in ("pausa","pausar","pausa akira","pausa las operaciones","deten las entradas"):return ("pause",None)
    if q in ("estado","estado de akira","estado mt5","saldo","balance","posiciones","ordenes pendientes","riesgo actual"):return ("state",None)
    if re.fullmatch(r"(activa|activar|desactiva|desactivar) (el )?(btc|bitcoin|oro|xau|xauusd|btcusdm|xauusdm)",q):
        return ("disable" if q.startswith("des") else "enable",symbol)
    if re.fullmatch(r"(mete|pon|coloca|abre|ejecuta) (una )?orden( ahora)?( (de|en) (btc|bitcoin|oro|xau|xauusd|btcusdm|xauusdm))?( ahora)?",q):
        return ("order",symbol)
    if q in ("actualiza noticias","actualiza fuentes","investiga el mercado","investigar mercado"):return ("research",None)
    return None

