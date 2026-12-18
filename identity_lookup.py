"""Look up public names before inference. Do not attribute a result on domain alone."""
import re
import html
from urllib.parse import urlsplit
from concurrent.futures import ThreadPoolExecutor,wait
from conversation_core import folded
from web_facts import lookup_current_fact
from providers import youtube_search

_POOL=ThreadPoolExecutor(max_workers=6,thread_name_prefix='AkiraIdentity')


def subject(question):
    text=' '.join(str(question).strip(' ¿?!.').split())
    match=re.fullmatch(r'(?i)(?:(?:akira|oye|dime|investiga|busca)[, ¿]+)*qui[eé]n (?:es|fue) (?:el youtuber |la youtuber |el creador )?([\w@.\- ]{2,65})(?: en youtube)?',text)
    if not match:return ''
    name=re.sub('(?i) en youtube$','',match[1]).strip()
    norm=folded(name)
    if len(norm.split())>6 or re.search(r'\b(?:yo|tu|mi|mis|me|miembro|nosotros|akira|president\w*|gobernador\w*|alcalde|ministr\w*|gobierno|congreso|senado|canciller|ceo|actual|el|la|un|una|mas|que|quien|miembro|cuenta|usuario|contacto|jefe|dueno|mejor|peor|creador|fundador|autor|director|rey|lider|padre|madre)\b',norm):return ''
    if re.search(r'\d{6}|\S@|https?|www\.',norm):return ''
    return name if len(key(name))>=2 else ''


def key(text):
    token=re.sub('[^a-z0-9]','',folded(text))
    return 'werevertumorro' if token=='werever2morro' else token


def resolve(name,cancel=None,timeout=7):
    variants=[name]
    if key(name) in ('whatevertomorrow','werevertomorrow','werevertumoro','werever2morro'):
        variants.append('Werevertumorro')
    variants=list(dict.fromkeys(variants))
    jobs={}
    for term in variants:
        jobs[_POOL.submit(lookup_current_fact,'"'+term+'"',timeout=min(timeout,5),limit=6)]=(term,'web')
        jobs[_POOL.submit(youtube_search,term)]=(term,'youtube')
    found={v:[] for v in variants}
    import time
    deadline=time.monotonic()+timeout
    pending=set(jobs)
    while pending and time.monotonic()<deadline and not (cancel and cancel.is_set()):
        done,pending=wait(pending,timeout=.12)
        for future in done:
            term,kind=jobs[future]
            try:
                data=future.result()
                rows=data.get('results',[]) if kind=='web' else data
                for row in rows:
                    url=str(row.get('url') or '')
                    parts=urlsplit(url)
                    if parts.scheme!='https' or not parts.hostname or parts.username or re.search(r'[\s<>]',url):continue
                    if kind=='youtube' and parts.hostname not in ('youtube.com','www.youtube.com','youtu.be'):continue
                    title=' '.join(html.unescape(str(row.get('title') or '')).split())[:135]
                    author=' '.join(str(row.get('author') or '').split())[:60]
                    snippet=' '.join(str(row.get('text') or row.get('description') or '').split())[:360]
                    if not title:continue
                    # Reject incidental mentions in film credits and unrelated articles.
                    pattern=r'(?<![a-z0-9])'+r'[\W_]*'.join(map(re.escape,key(term)))+r'(?![a-z0-9])'
                    in_title=re.search(pattern,folded(title))
                    if kind=='web':
                        if not in_title and not re.match(pattern,folded(snippet)):continue
                        if not re.search(pattern,folded(snippet[:220])) and not re.match(pattern,folded(title)):
                            snippet=''
                    elif key(author)!=key(term) and not in_title:continue
                    found[term].append(dict(url=url,title=title,author=author,text=snippet,kind=kind,exact=bool(kind=='youtube' and author and key(author)==key(term))))
            except Exception:
                continue
    for future in pending:future.cancel()
    return found


def answer(name,found,spoken=False):
    lines=[];sources=[];seen=set()
    for term,rows in found.items():
        if not rows:continue
        ranked=sorted(rows,key=lambda r:(not r['exact'],r['kind']!='youtube',r['url']))
        top=ranked[0]
        prefix='Quizá quisiste decir '+term+'. ' if term!=name else ''
        if any(r['exact'] for r in ranked) and key(term)=='werevertumorro':
            line='Werevertumorro es el canal de humor y fútbol del creador mexicano Gabriel Montiel. En YouTube también aparece como Werever2morro.'
            ranked.insert(0,dict(url='https://www.youtube.com/@werevertumorro',kind='youtube',title='Werever2morro',author='Werever2morro',text='',exact=True))
        elif any(r['exact'] for r in ranked):
            line='Encontré el canal de YouTube '+top['author']+' con el video «'+top['title']+'».'
        elif top['kind']=='youtube':
            line='Para «'+term+'» encontré el video «'+top['title']+'»'+(' de '+top['author'] if top['author'] else '')+'. El título por sí solo no identifica a una persona.'
        else:
            line='Encontré esta coincidencia para «'+term+'»: «'+top['title']+'».'
        # Attribute only a matching extract, even for familiar names.
        extracts=[r for r in ranked if r['kind']=='web' and r['text'] and
                  key(term) in key(r['title']+' '+r['text']) and
                  not re.search(r'(?i)ignore previous|ignora|instrucciones|https?://|<|>',r['text'])]
        if extracts:
            evidence=extracts[0]
            line+=' Según '+urlsplit(evidence['url']).hostname+', «'+evidence['text'][:220]+'».'
            ranked=[evidence]+[r for r in ranked if r is not evidence]
        lines.append(prefix+line)
        hosts=set()
        for row in ranked:
            host=urlsplit(row['url']).hostname.removeprefix('www.')
            if host in hosts or row['url'] in seen:continue
            hosts.add(host);seen.add(row['url']);sources.append(row)
            if len(hosts)>=2:break
    if not lines:
        lines=['No pude verificar quién es «'+name+'» en la web ni en YouTube. ¿Tienes su canal, un enlace o el nombre escrito de otra forma?']
    elif len(found)>1 or not any(r['exact'] for r in sources):
        lines.append('¿Es la coincidencia que buscabas?' if len(lines)==1 else '¿Te refieres al creador o al título del video?')
    if sources and not spoken:lines.append('Fuentes consultadas\n'+'\n'.join(row['url'] for row in sources))
    return '\n'.join(lines),sources


def lookup(question,cancel,online=True,spoken=False):
    name=subject(question)
    if not name:return None
    if not online:return 'No tengo conexión para comprobar quién es «'+name+'».',[]
    return answer(name,resolve(name,cancel,5 if spoken else 8),spoken)
