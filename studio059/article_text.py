"""Public official-source text extraction, no arbitrary URL navigation or paywall bypass."""
from html.parser import HTMLParser
from urllib.parse import urlsplit
import re
HOSTS={"www.federalreserve.gov","www.bls.gov","www.bea.gov","www.ecb.europa.eu","www.bankofengland.co.uk","www.imf.org","www.bis.org","www.sec.gov"}
def allowed(url):
    u=urlsplit(url)
    return u.scheme=="https" and u.hostname in HOSTS and not u.username and not u.password and u.port in (None,443) and not u.fragment and not u.query
class Paragraphs(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True);self.skip=0;self.current=None;self.parts=[]
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","nav","header","footer","aside","noscript"):self.skip+=1
        if not self.skip and tag in ("p","h1","h2","h3","li") and self.current is None:self.current=[]
    def handle_endtag(self,tag):
        if tag in ("script","style","nav","header","footer","aside","noscript"):self.skip=max(0,self.skip-1)
        if tag in ("p","h1","h2","h3","li") and self.current is not None:
            t=re.sub(r"\s+"," "," ".join(self.current)).strip();self.current=None
            if len(t)>=35 and t not in self.parts:self.parts.append(t)
    def handle_data(self,data):
        if not self.skip and self.current is not None:self.current.append(data)
def extract(html):
    p=Paragraphs();p.feed(html);return "\n".join(p.parts)[:16000]
def read(url):
    if not allowed(url):raise ValueError("Solo lectura automática de páginas oficiales HTTPS permitidas; adjunta texto autorizado para otras fuentes.")
    from .research_hub import get
    body=get(url,limit=1_500_000).decode("utf-8",errors="replace")
    result=extract(body)
    if len(result)<150:raise ValueError("No se pudo extraer contenido suficiente")
    return result
