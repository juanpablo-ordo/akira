"""Opt-in general research. Bounded fixed-origin APIs. No model-selected URLs executed."""
from urllib.parse import urlencode,quote
from html import unescape
import re
from .research_hub import js,gdelt
from .article_text import allowed,read

def search(query):
    q=" ".join(query.split())[:200]
    if not q:raise ValueError("Pregunta vacía")
    out=[];errors={}
    # Wikipedia extracts provide text rather than snippets alone; not current news.
    for lang in ("es","en"):
        try:
            params={"action":"query","generator":"search","gsrsearch":q,"gsrlimit":3,"prop":"extracts|info","inprop":"url","exintro":1,"explaintext":1,"exchars":1200,"format":"json","formatversion":2}
            data=js("https://"+lang+".wikipedia.org/w/api.php?"+urlencode(params),limit=150000)
            for row in data.get("query",{}).get("pages",[]):
                if row.get("extract") and row.get("fullurl"):
                    out.append({"title":row["title"],"url":row["fullurl"],"text":row["extract"][:1200],"kind":"encyclopedia_extract"})
            if out:break
        except Exception as e:errors["Wikipedia "+lang]=type(e).__name__
    # GDELT is a news index; title only, no claim of article reading.
    terms=re.findall(r"[\wáéíóúñ]{3,}",q)[:6]
    if terms:
        try:
            out.extend({"title":r["title"],"url":r["url"],"text":r["title"],"kind":"indexed_headline","indexed_at":r.get("indexed_at")} for r in gdelt(" ".join(terms))[:4])
        except Exception as e:errors["GDELT"]=type(e).__name__
    for row in out:
        if row["kind"]=="indexed_headline" and allowed(row["url"]):
            try:row["text"]=read(row["url"]);row["kind"]="official_article_extract"
            except Exception:pass
    return {"results":out[:7],"errors":errors}
def evidence(data):
    return [{"id":i+1,"title":r["title"][:120],"text":r["text"][:500],"kind":r["kind"]} for i,r in enumerate(data["results"][:3])]

