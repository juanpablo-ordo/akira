"""Bounded local PDF and subtitle extraction. No OCR/vision claims."""
import re
def pdf_text(path):
    from PySide6.QtPdf import QPdfDocument
    doc=QPdfDocument(None)
    try:
        err=doc.load(str(path))
        if err!=QPdfDocument.Error.None_:raise ValueError("No se pudo abrir el PDF")
        pages=[]
        for i in range(min(80,doc.pageCount())):
            text=doc.getAllText(i).text()
            if text.strip():pages.append("Página "+str(i+1)+": "+text)
            if sum(map(len,pages))>120000:break
        return "\n".join(pages),doc.pageCount()
    finally:doc.close()
def passages(text,query,limit=2200):
    tokens=set(re.findall(r"\w{3,}",query.casefold()))
    chunks=[text[i:i+700] for i in range(0,len(text),600)]
    ranked=sorted(enumerate(chunks),key=lambda p:(-len(tokens&set(re.findall(r"\w{3,}",p[1].casefold()))),p[0]))
    chosen=sorted(ranked[:max(1,limit//700)],key=lambda x:x[0])
    return "\n".join(t for i,t in chosen)[:limit]

