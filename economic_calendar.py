"""Official releases and the international weekly calendar. All network access belongs to ContextWorker jobs."""
from datetime import datetime, timezone
from html.parser import HTMLParser
from zoneinfo import ZoneInfo
import re

from scheduled_events import schedule, SOURCE

TTL = 7200
NY = 'America/New_York'
CENSUS_LIST = 'https://www.census.gov/economic-indicators/calendar-listview.html'
URLS = {
    'Fed': SOURCE,
    'Forex Factory': 'https://nfs.faireconomy.media/ff_calendar_thisweek.json',
    'BLS': 'https://www.bls.gov/schedule/news_release/bls.ics',
    'BEA': 'https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics',
    'Census': 'https://www.census.gov/economic-indicators/calendar-listview-{}.html',
    'BCE': 'https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html',
    'BoE': 'https://www.bankofengland.co.uk/monetary-policy/upcoming-mpc-dates',
}
MONTHS = 'January February March April May June July August September October November December'.split()
MONTH = '(' + '|'.join(MONTHS) + ')'
HIGH = re.compile(r'consumer price index|producer price index|employment situation|job openings|employment cost index|personal income and outlays|gross domestic product|\bGDP\b|retail and food services|durable goods', re.I)


def release(source, title, stamp, high=True):
    title = ' '.join(title.split())[:180]
    return dict(source=source, title=title, scheduled=stamp, high=high,
                currency={'BCE':'EUR','BoE':'GBP'}.get(source,'USD'),
                kind='scheduled_release', url=URLS[source].format(datetime.fromtimestamp(stamp, timezone.utc).year))


def ical(source, raw):
    raw = re.sub(r'\r?\n[ \t]', '', raw)
    if 'BEGIN:VCALENDAR' not in raw or 'END:VCALENDAR' not in raw:
        raise ValueError('Calendario iCal incompleto')
    revisions = {}
    for block in re.findall(r'BEGIN:VEVENT(.*?)END:VEVENT', raw, re.S):
        fields = {}
        for line in block.splitlines():
            prop, _, val = line.partition(':')
            name, _, params = prop.partition(';')
            fields[name.upper()] = val.strip()
            if name.upper() == 'DTSTART':
                fields['params'] = params
        uid = fields.get('UID') or block
        seq = fields.get('SEQUENCE','0')
        if not seq.isdigit() or len(seq)>10:
            continue
        if uid not in revisions or revisions[uid][0] <= int(seq):
            revisions[uid] = (int(seq), fields)
    for _, f in revisions.values():
        title = f.get('SUMMARY','').replace(r'\,', ',')
        if not title or f.get('STATUS','').upper() in ('CANCELLED','TENTATIVE'):
            continue
        value = f.get('DTSTART','')
        if not re.fullmatch(r'\d{8}T\d{6}Z?', value):
            continue
        if value.endswith('Z'):
            zone = timezone.utc
        elif re.search(r'(?i)(?:^|;)TZID="?(?:America/New_York|US/Eastern|US-Eastern|Eastern Standard Time)"?(?:$|;)',f.get('params','')):
            zone = ZoneInfo(NY)
        else:
            continue  # no floating or all-day timestamps
        try:
            stamp = datetime.strptime(value.rstrip('Z'),'%Y%m%dT%H%M%S').replace(tzinfo=zone).timestamp()
        except ValueError:
            continue
        yield release(source, title, stamp, bool(HIGH.search(title)) and not title.lower().startswith('state '))


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.skip = False

    def handle_starttag(self, tag, attrs):
        if tag in ('script','style'):
            self.skip = True

    def handle_endtag(self, tag):
        if tag in ('script','style'):
            self.skip = False

    def handle_data(self, value):
        if not self.skip:
            self.parts.append(value)


def html_releases(source, raw):
    parser = VisibleText()
    parser.feed(raw)
    data = ' '.join(' '.join(parser.parts).split())
    if source == 'BEA':
        year=re.search(r'Year\s+(20\d\d)\b',data)
        if not year:return
        pattern=(MONTH+r' (\d{1,2}) (\d{1,2}):(\d{2}) ([AP]M) (?:N\s*ews |D\s*ata )?'
                 r'(GDP|Gross Domestic Product|Personal Income and Outlays|U\.S\. International Trade in Goods and Services)\b')
        for month,day,hour,minute,ampm,title in re.findall(pattern,data):
            dt=datetime(int(year[1]),MONTHS.index(month)+1,int(day),int(hour)%12+12*(ampm=='PM'),int(minute),tzinfo=ZoneInfo(NY))
            yield release(source,title,dt.timestamp(),bool(HIGH.search(title)))
    elif source == 'BLS':
        pattern = (MONTH+r' (\d{1,2}), (20\d\d) (\d{1,2}):(\d{2}) ([AP]M) '
                   r'(Employment Situation|Consumer Price Index|Producer Price Index|Job Openings and Labor Turnover Survey|Employment Cost Index)\b')
        for month,day,year,hour,minute,ampm,title in re.findall(pattern,data):
            dt = datetime(int(year),MONTHS.index(month)+1,int(day),int(hour)%12+12*(ampm=='PM'),int(minute),tzinfo=ZoneInfo(NY))
            yield dict(release(source,title,dt.timestamp()),url=f'https://www.bls.gov/schedule/{year}/home.htm')
    elif source == 'Fed':
        sections = re.split(r'(20\d\d) FOMC Meetings', data)
        for year, body in zip(sections[1::2], sections[2::2]):
            body = body.split('Note:')[0]
            pattern = MONTH + r'(?:\s*/\s*' + MONTH + r')?\s+\d{1,2}\s*[-–]\s*(\d{1,2})\b(?!\s*\*?\s*Monetary Policy Strategy)'
            for m1,m2,day in re.findall(pattern, body, re.I):
                for minute,title in ((0,'decisión FOMC'),(30,'conferencia FOMC')):
                    dt = datetime(int(year),MONTHS.index((m2 or m1).title())+1,int(day),14,minute,tzinfo=ZoneInfo(NY))
                    yield release(source,title,dt.timestamp())
    elif source == 'BCE':
        for day,month,year in re.findall(r'(\d{2})/(\d{2})/(20\d\d)\s+Governing Council of the ECB:\s*monetary policy meeting.{0,100}?\(Day 2\)',data,re.I):
            for minute,title in ((15,'Decisión de tipos del BCE'),(45,'Conferencia del BCE')):
                dt = datetime(int(year),int(month),int(day),14,minute,tzinfo=ZoneInfo('Europe/Berlin'))
                yield release(source,title,dt.timestamp())
    elif source == 'BoE':
        sections = re.split(r'(20\d\d) (?:confirmed|provisional|indicative) dates',data,flags=re.I)
        for year,body in zip(sections[1::2],sections[2::2]):
            for day,month in re.findall(r'Thursday (\d{1,2}) '+MONTH+r' (?=.{0,24}MPC)',body):
                dt = datetime(int(year),MONTHS.index(month)+1,int(day),12,tzinfo=ZoneInfo('Europe/London'))
                yield release(source,'Decisión de tipos del Banco de Inglaterra',dt.timestamp())
    elif source == 'Census':
        pattern = (r'(Advance Monthly Sales for Retail and Food Services|Advance Report on Durable Goods(?:--Manufacturers.{0,60}?Orders)?|New Residential (?:Construction|Sales)|'
                   r'Advance Report on Manufacturers.{0,65}?Durable Goods.{0,45}?)\s+'+MONTH+
                   r' (\d{1,2}), (20\d\d) (\d{1,2}):(\d{2}) ([AP]M)')
        for title,month,day,year,hour,minute,ampm in re.findall(pattern,data,re.I):
            h = int(hour)%12 + 12*(ampm.upper()=='PM')
            dt = datetime(int(year),MONTHS.index(month.title())+1,int(day),h,int(minute),tzinfo=ZoneInfo(NY))
            yield release(source,title,dt.timestamp(),bool(HIGH.search(title)))


def international(source, raw):
    """Weekly export. Forecasts are estimates and never directional signals."""
    import json
    data = json.loads(raw)
    if not isinstance(data,list) or len(data)>2000:
        raise ValueError('Calendario semanal inválido')
    for row in data:
        if not isinstance(row,dict):
            continue
        currency, impact = row.get('country'), row.get('impact')
        title = row.get('title')
        if (not isinstance(currency,str) or not re.fullmatch('[A-Z]{3}|All',currency)
                or impact not in ('High','Medium','Low') or not isinstance(title,str) or not title.strip()):
            continue
        try:
            when = datetime.fromisoformat(row['date'].replace('Z','+00:00'))
        except (ValueError,AttributeError,KeyError):
            continue
        if when.tzinfo is None:
            continue
        def number(key):
            value = str(row.get(key,'')).strip()
            return value if re.fullmatch(r'[+−-]?[0-9.,]{1,18}[%KMBT]?',value) else ''
        yield dict(release(source,title,when.timestamp(),impact=='High'),currency=currency,
                   impact=impact,forecast=number('forecast'),previous=number('previous'))


BLS_BULLETINS={
    'cpi':'Consumer Price Index','empsit':'Employment Situation',
    'ppi':'Producer Price Index','jolts':'Job Openings and Labor Turnover Survey'}

def bulletin_dates(raw,url,title):
    parser=VisibleText()
    parser.feed(raw)
    data=' '.join(' '.join(parser.parts).split())
    months={m[:3].lower():i+1 for i,m in enumerate(MONTHS)}
    pattern=r'\b([A-Za-z]{3,9})\.? (\d{1,2}), (20\d\d) (\d{1,2}):(\d{2}) ([AP]M)\b'
    for m,d,y,h,minute,ampm in re.findall(pattern,data):
        month=months.get(m[:3].lower())
        if not month or not 1<=int(h)<=12:continue
        try:
            dt=datetime(int(y),month,int(d),int(h)%12+12*(ampm=='PM'),int(minute),tzinfo=ZoneInfo(NY))
        except ValueError:continue
        yield dict(release('BLS',title,dt.timestamp()),url=url)

def download(source, year):
    from studio059.research_hub import get
    def read(url):
        # Keep time for alternatives inside the worker's 40-second limit.
        return get(url,limit=4000000,timeout=4 if source=='BLS' else 8).decode('utf-8-sig',errors='replace')
    parser = {'BEA':ical,'BLS':ical,'Forex Factory':international}.get(source,html_releases)
    try:
        rows = list(parser(source,read(URLS[source].format(year))))
    except (OSError,ValueError):
        if source not in ('BLS','Census','BEA'):raise
        rows = []
    if source=='Census':
        def requested_year(row):
            return datetime.fromtimestamp(row['scheduled'],ZoneInfo(NY)).year==year
        rows = [row for row in rows if requested_year(row)]
        if not rows:
            rows = [dict(row,url=CENSUS_LIST) for row in parser(source,read(CENSUS_LIST)) if requested_year(row)]
    if not rows and source=='BLS':
        try:rows = list(html_releases(source,read(f'https://www.bls.gov/schedule/{year}/home.htm')))
        except (OSError,ValueError):rows=[]
    if source in ('BEA','BLS'):
        today=datetime.now(ZoneInfo(NY))
        if not any(r['scheduled']>=today.timestamp() for r in rows):
            urls=(['https://www.bea.gov/news/schedule','https://www.bea.gov/news/schedule/next-year'] if source=='BEA'
                  else [f'https://www.bls.gov/schedule/{year+1}/home.htm'] if today.month==12 else [])
            for url in urls:
                try:
                    more=[dict(r,url=url) for r in html_releases(source,read(url)) if r['scheduled']>=today.timestamp()]
                except (OSError,ValueError):continue
                if more:
                    rows.extend(more)
                    break
    if source=='BLS' and not any(today.timestamp()<=r['scheduled']<=today.timestamp()+35*86400 for r in rows):
        for code,title in BLS_BULLETINS.items():
            url=f'https://www.bls.gov/schedule/news_release/{code}.htm'
            try:rows.extend(bulletin_dates(read(url),url,title))
            except (OSError,ValueError):continue
    rows.sort(key=lambda e:e['scheduled'])
    if not rows:
        raise ValueError('Sin fechas reconocibles en '+source)
    # Bound cache size before the worker copies it into snapshots.
    if source!='Fed':
        now=datetime.now(timezone.utc).timestamp()
        rows=[r for r in rows if now-86400<=r['scheduled']<=now+60*86400]
    return rows


def jobs(now):
    dt = datetime.fromtimestamp(now,ZoneInfo(NY))
    result = {'calendar:'+s:(1800,lambda s=s:download(s,dt.year)) for s in URLS}
    # Respect the export refresh cadence. One fetch per hour for all markets.
    result['calendar:Forex Factory'] = (3600,result['calendar:Forex Factory'][1])
    if dt.month == 12:
        result['calendar:CensusNext'] = (21600,lambda:download('Census',dt.year+1))
    return result


def collect(sources, now, enabled=True):
    """Snapshot with explicit coverage gaps. Recheck expiry at order time."""
    status, events, years = {}, {}, {}
    for key in jobs(now):
        name = key.split(':')[1]
        source = 'Census' if name=='CensusNext' else name
        row = (sources.get(key) or {}) if enabled else {}
        updated = row.get('updated') or 0
        if not isinstance(updated,(float,int)) or not 0 < updated <= now:
            updated = 0
        ttl = 43200 if name=='CensusNext' else TTL
        fresh = bool(updated and now-updated < ttl and not row.get('error'))
        rows = row.get('data')
        count = 0
        if fresh and isinstance(rows,list):
            for item in rows:
                if not isinstance(item,dict) or item.get('source')!=source:
                    continue
                t = item.get('scheduled')
                title = item.get('title')
                if not isinstance(t,(int,float)) or not now-370*86400<=t<=now+370*86400 or not isinstance(title,str) or not title:
                    continue
                if source=='Fed' and title=='decisión FOMC':
                    years.setdefault(str(datetime.fromtimestamp(t,timezone.utc).year),set()).add(t)
                if t<now-43200:
                    continue
                count += t >= now
                if t <= now+35*86400:
                    events[(t,title,source)] = dict(item, expires=updated+ttl, id=f'{source}/{t}/{title}')
        state = ('desactivado' if not enabled else 'error' if row.get('error') else
                 'pendiente' if not updated else 'vencido' if not fresh else 'actualizado' if count else 'sin próximas fechas')
        status[name] = dict(state=state,updated=updated,upcoming=count,url=URLS[source].format(datetime.fromtimestamp(now,timezone.utc).year+(name=='CensusNext')))
        if fresh and source=='Census' and isinstance(rows,list) and rows and isinstance(rows[0],dict) and rows[0].get('url')==CENSUS_LIST:
            status[name]['url']=CENSUS_LIST
        if fresh and source in ('BLS','BEA') and isinstance(rows,list):
            first=next((r for r in rows if isinstance(r,dict) and isinstance(r.get('scheduled'),(float,int)) and r['scheduled']>=now),{})
            url=first.get('url','')
            if isinstance(url,str) and url.startswith(('https://www.bea.gov/news/schedule','https://www.bls.gov/schedule/')):
                status[name]['url']=url
    return {'sources':status,'fed_years':[y for y,dates in years.items() if len(dates)>=7],'events':[events[k] for k in sorted(events)]}


def agenda(calendar, now):
    active = [r for r in (calendar or {}).get('events',[]) if now<r['expires']]
    # Preserve the offline schedule on a partial response. Only a complete
    # year of regular decisions can supersede the built-in dates.
    fed = (calendar or {}).get('sources',{}).get('Fed',{})
    years = (calendar or {}).get('fed_years',[]) if 0<=now-fed.get('updated',0)<TTL else []
    seen = {(r['scheduled'],r['title']) for r in active}
    for stamp,title in schedule():
        if not now-43200<=stamp<=now+35*86400 or (stamp,title) in seen:
            continue
        year = datetime.fromtimestamp(stamp,timezone.utc).year
        if str(year) not in years:
            active.append(dict(release('Fed',title,stamp),offline=True,id=f'Fed/{stamp}'))
    # An external duplicate must never bypass the user's Fed/US/Europe
    # switches. Keep supplementary data in the agenda, not the entry gate.
    official = {(r['currency'],r['scheduled']) for r in active if r['source']!='Forex Factory' and r['high']}
    active = [dict(r,secondary=True) if r['source']=='Forex Factory' and
              (r['currency'],r['scheduled']) in official else r for r in active]
    return sorted(active,key=lambda r:r['scheduled'])


def pairs(calendar, now):
    return [(r['scheduled'],r['title']) for r in agenda(calendar,now) if r['high'] and not r.get('secondary')]


def pause_enabled(policy, row):
    if not policy['enabled'] or not row['high'] or row.get('secondary'):
        return False
    if row['source']=='Forex Factory':
        return policy.get('international_pause',False)
    if row['source']=='Fed':
        return policy['fomc_pause']
    if row['currency']=='USD':
        return policy.get('macro_pause',True)
    return policy.get('europe_pause',False)


def window(policy, now, calendar):
    from scheduled_events import fomc_window
    result = fomc_window(policy,now)
    usd = policy.get('macro_pause',True)
    europe = policy.get('europe_pause',False)
    result.update(enabled=bool(policy['enabled'] and (policy['fomc_pause'] or usd or europe or policy.get('international_pause',False))),
                  allowed=True,reason='',paused_until=None,coverage='Fed, BLS, BEA, Census, BCE, BoE y semana internacional de Forex Factory. No cubre anuncios imprevistos.')
    if not result['enabled']:
        return result
    pad = policy['event_pause_minutes']*60
    end = now
    labels = []
    for r in agenda(calendar,now):
        use = pause_enabled(policy,r)
        stamp = r['scheduled']
        if use and r['high'] and stamp-pad<=end and now<stamp+pad:
            end = max(end, stamp+pad)
            labels.append(r['title'])
    if labels:
        until = datetime.fromtimestamp(end,timezone.utc).strftime('%d/%m %H:%M UTC')
        result.update(allowed=False,paused_until=end,events=labels,
                      reason='Pausa por '+', '.join(labels)+'. Entradas y pendientes propias suspendidas hasta '+until+'. Se mantienen los SL/TP.')
    return result


def describe(calendar, policy, now, locale):
    calendar = calendar or collect({},now)
    gate = window(policy,now,calendar)
    lines = [f"Hora local · {locale.timezone}   |   Ventana de ±{policy['event_pause_minutes']} min",
             gate['reason'] or 'Sin pausa programada activa.',
             'Las horas de bancos centrales son las habituales y pueden cambiar. El respaldo local solo incluye la Fed.',
             'Las pausas protegen toda la cuenta. Una fuente vencida o con error deja de generar pausas. Pueden faltar anuncios.',
             'Forex Factory cubre la semana en curso. Las previsiones son estimaciones.',
             '', 'PRÓXIMOS 35 DÍAS']
    for r in agenda(calendar,now):
        t = r['scheduled']
        if t+policy['event_pause_minutes']*60<=now:
            continue
        mode = 'Pausa' if pause_enabled(policy,r) else 'Aviso'
        if r['source']=='Forex Factory':
            mode += ' · impacto '+{'High':'alto','Medium':'medio','Low':'bajo'}[r['impact']]
            if r.get('secondary'):mode+=' · coincide con fuente oficial'
            if r.get('forecast'):mode+=' · previsión '+r['forecast']
            if r.get('previous'):mode+=' · anterior '+r['previous']
        source = r['source']+(' local' if r.get('offline') else '')
        lines.append(f"{locale.format(t)} · {source} · {r['currency']} · {mode} · {r['title']}")
    if lines[-1]=='PRÓXIMOS 35 DÍAS':
        lines.append('Sin fechas disponibles en esta ventana.')
    lines.extend(['','ESTADO DE LAS FUENTES'])
    for name,row in calendar.get('sources',{}).items():
        last = locale.format(row['updated']) if row['updated'] else 'sin lectura'
        lines.append(f"{name} · {row['state']} · {last}\n{row['url']}")
    return '\n'.join(lines)


if __name__ == '__main__':
    # Public reachability is diagnostic only, independent of deterministic tests.
    from concurrent.futures import ThreadPoolExecutor

    def check(pair):
        key, (_, run) = pair
        try:
            dates = run()
            now = datetime.now(timezone.utc).timestamp()
            return f'{key} upcoming={sum(r["scheduled"]>=now for r in dates)}'
        except Exception as exc:
            return f'{key} unavailable={type(exc).__name__}'

    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(check,jobs(datetime.now(timezone.utc).timestamp()).items()):
            print(result)
