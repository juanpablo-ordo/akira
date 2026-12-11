"""Opt-in retrieval from local conversations, never a source of tool authorization."""
import re,unicodedata
from math import log
def tokens(text):
    plain="".join(c for c in unicodedata.normalize("NFKD",text.casefold()) if not unicodedata.combining(c))
    return set(re.findall(r"\b\w{3,}\b",plain))-{"que","por","para","una","con","los","las","del","como","what","the","and","for","you","esta","esto","akira"}
def recall(query,turns,archives,limit=900):
    q=tokens(query)
    if not q:return ""
    candidates=[]
    def add(rows,source):
        for i in range(len(rows)-1):
            a,b=rows[i:i+2]
            if a[0]!="user" or b[0]!="assistant":continue
            txt=str(a[1])[:350]+"\nRespuesta anterior (no verificada): "+str(b[1])[:450]
            words=tokens(txt);hits=len(q&words)
            if hits:candidates.append((hits/(1+log(max(2,len(words)))),source,txt))
    add(turns[:-2] if len(turns)>2 else [],"Chat actual")
    for row in sorted(archives.values(),key=lambda x:x.get("stamp",0),reverse=True)[:40]:add(row.get("turns",[])[-60:],"Chat archivado")
    out=[];seen=set()
    for _,source,txt in sorted(candidates,reverse=True):
        if txt in seen:continue
        seen.add(txt);out.append(source+": "+txt)
        if len("\n".join(out))>=limit:break
    return "\n".join(out)[:limit]

