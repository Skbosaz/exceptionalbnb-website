"""Showing calendar for two houses (62nd St and Hillery).

Reads bookings from Hostaway (read only) and writes a web page plus one calendar
feed per house. No guest names, channels, prices or booking ids are written.

  python3 build.py OUTDIR          web page + feeds
  python3 build.py OUTDIR --print  also print.html / print-<house>.html (letter size)

Credentials: HOSTAWAY_ACCOUNT_ID and HOSTAWAY_API_KEY from the environment, or
from backend/.env when run locally. Standard library only.
"""
import calendar, hashlib, json, os, sys, urllib.parse, urllib.request
from datetime import date, datetime, timedelta as T, timezone

AZ = timezone(T(hours=-7))          # Arizona has no daylight saving
NOW = datetime.now(AZ)
TODAY = NOW.date()
SITE = 'exceptionalbnb.com/showings'
CONFIRMED = ('new', 'modified', 'ownerStay')
CHECKIN, CHECKOUT = 16, 10          # standard times; showable from 4pm on checkout day
HOUSES = [('62nd', '62nd St', 80183), ('hillery', 'Hillery', 143973)]
BLUE, YEL, YB, INK, MUT = '#2f5d8a', '#ffe08a', '#c99a1a', '#17203a', '#4d5876'
CW, RH, BH, TOP = 52, 37, 20, 34


# ---------- Hostaway ----------
def creds():
    k = ('HOSTAWAY_ACCOUNT_ID', 'HOSTAWAY_API_KEY')
    if all(os.environ.get(x) for x in k):
        return [os.environ[x] for x in k]
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../backend/.env')
    env = dict(l.strip().split('=', 1) for l in open(p) if '=' in l and not l.startswith('#'))
    return [env[x].strip('"\'') for x in k]


def fetch():
    acct, key = creds()
    ua = {'User-Agent': 'showings-calendar'}
    body = urllib.parse.urlencode({'grant_type': 'client_credentials', 'client_id': acct,
                                   'client_secret': key, 'scope': 'general'}).encode()
    api = 'https://api.hostaway.com/v1/'
    tok = json.load(urllib.request.urlopen(urllib.request.Request(api + 'accessTokens', body, ua), timeout=30))['access_token']
    ua['Authorization'] = 'Bearer ' + tok
    out = {}
    for slug, _, lid in HOUSES:
        rows, off = [], 0
        while True:
            q = urllib.parse.urlencode({'listingId': lid, 'departureStartDate': TODAY - T(31), 'limit': 100, 'offset': off})
            r = json.load(urllib.request.urlopen(urllib.request.Request(api + 'reservations?' + q, headers=ua), timeout=30))
            if r.get('status') != 'success':
                raise SystemExit('Hostaway did not answer normally; keeping the old calendar')
            rows += r['result']; off += 100
            if len(r['result']) < 100:
                break
        out[slug] = clean(rows)
    return out


def clean(rows):
    s = []
    for r in rows:
        if r['status'] in CONFIRMED:
            ci = r.get('checkInTime'); co = r.get('checkOutTime')
            s.append({'a': date.fromisoformat(r['arrivalDate']), 'b': date.fromisoformat(r['departureDate']),
                      'ci': CHECKIN if ci is None else int(ci), 'co': CHECKOUT if co is None else int(co),
                      'uid': hashlib.sha256(f"showing-{r['id']}".encode()).hexdigest()[:20]})
    return sorted(s, key=lambda x: (x['a'], x['b']))


def hr(h):
    return 'noon' if h == 12 else f'{(h - 1) % 12 + 1}{"am" if h < 12 else "pm"}'


# ---------- drawing ----------
def month(y, m, stays):
    first = date(y, m, 1); last = date(y, m, calendar.monthrange(y, m)[1])
    lead = (first.weekday() + 1) % 7
    W, H = CW * 7 + 2, TOP + 6 * RH + 2
    o = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{first:%B %Y}"><text x="1" y="14" font-size="15" font-weight="700" fill="{INK}">{first:%B %Y}</text>']
    for i, d in enumerate('Sun Mon Tue Wed Thu Fri Sat'.split()):
        o.append(f'<text x="{i * CW + 5}" y="29" font-size="9.5" fill="{MUT}">{d}</text>')
    pos = lambda d: ((lead + d.day - 1) % 7 * CW + 1, TOP + (lead + d.day - 1) // 7 * RH + 1)
    arr = {s['a']: s for s in stays}; dep = {s['b']: s for s in stays}
    for k in range(last.day):
        d = first + T(k); x, y = pos(d); past = d < TODAY
        o.append(f'<rect x="{x}" y="{y}" width="{CW}" height="{RH}" fill="{"#eceff3" if past else "#fff"}" stroke="#c6cfda" stroke-width=".8"/>'
                 f'<text x="{x + 4}" y="{y + 11}" font-size="10.5" fill="{"#707a8c" if past else INK}">{d.day}</text>')
    def tag(x, y, a, b):
        o.append(f'<rect x="{x + 1.2}" y="{y}" width="{CW / 2 - 2.4}" height="{BH}" fill="{YEL}" stroke="{YB}" stroke-width=".7"/>')
        for j, t in enumerate((a, b)):
            o.append(f'<text x="{x + CW / 4}" y="{y + 8.4 + j * 8}" font-size="7.2" font-weight="600" text-anchor="middle" fill="{INK}">{t}</text>')
    for k in range(last.day):
        d = first + T(k); x, y = pos(d)
        if d < TODAY:
            continue
        if d in arr and d not in dep and arr[d]['ci'] > 12:
            tag(x, y + 15, 'before', hr(min(arr[d]['ci'], CHECKIN)))
        if d in dep and d not in arr:
            tag(x + CW / 2, y + 15, *(('ask', 'us') if dep[d]['co'] > CHECKOUT else ('after', '4pm')))
    for s in stays:
        a, b = s['a'], s['b']; d = max(a, first)
        while d <= min(b, last):                       # one bar piece per week
            we = min(b, last, d + T(6 - (d.weekday() + 1) % 7))
            x0, y = pos(d); x1, _ = pos(we); y += 15
            sx = x0 + ((1.5 if s['ci'] <= 12 and a not in dep else CW / 2 + 1) if d == a else 0)
            ex = x1 + (CW / 2 - 1 if we == b else CW)
            L, R = (4 if d == a else 0), (4 if we == b else 0)
            right = f'a4 4 0 0 1 4 4v{BH - 8}a4 4 0 0 1 -4 4' if R else f'v{BH}'
            left = f'a4 4 0 0 1 -4 -4v-{BH - 8}a4 4 0 0 1 4 -4' if L else ''
            o.append(f'<path d="M{sx + L} {y}H{ex - R}{right}H{sx + L}{left}Z" fill="{BLUE}"/>')
            if ex - sx >= 45:
                o.append(f'<text x="{(sx + ex) / 2}" y="{y + 14}" font-size="11" font-weight="600" text-anchor="middle" fill="#fff">Booked</text>')
            d = we + T(1)
    return ''.join(o) + '</svg>'


def months():
    """This month through May 2027, and never fewer than six months."""
    y, m, out = TODAY.year, TODAY.month, []
    while len(out) < 6 or (y, m) <= (2027, 5):
        out.append((y, m)); y, m = (y + m // 12, m % 12 + 1)
    return out


def notes(stays):
    ms = months(); end = date(*ms[-1], calendar.monthrange(*ms[-1])[1])
    arr = {s['a']: s for s in stays}; dep = {s['b']: s for s in stays}; n = []
    for d in sorted(set(arr) | set(dep)):
        if not TODAY <= d <= end:
            continue
        day = f'{d:%B} {d.day}'
        if d in arr and d in dep:
            n.append(f'{day}: one guest leaves and the next arrives. No showing time that day.')
        elif d in arr and arr[d]['ci'] < CHECKIN:
            n.append(f'{day}: early check-in at {hr(arr[d]["ci"])} is already approved.')
        elif d in dep and dep[d]['co'] > CHECKOUT:
            n.append(f'{day}: late checkout at {hr(dep[d]["co"])} is already approved, so ask us what time works.')
    return ''.join(f'<li>{x}</li>' for x in n)


KEY = f'''<div class="key"><div><i class="b"></i><span><b>Booked.</b> Guest in the house.</span></div>
<div><i class="y">after<br>4pm</i><span><b>Checkout day.</b> Guests are out by 10am, then we clean. Showable 4pm and after if no one is arriving. Guests can request late checkout, which we'll deny if there's a showing.</span></div>
<div><i class="y">before<br>4pm</i><span><b>Arrival day.</b> Check-in is 4pm. Guests can request early check-in, which we'll deny if there's a showing.</span></div></div>'''
KEYCSS = f'''.key{{display:grid;grid-template-columns:minmax(0,.7fr) minmax(0,1.4fr) minmax(0,1.2fr);gap:14px 26px}}.key div{{display:flex;gap:9px;align-items:flex-start}}
.key i{{flex:none;width:34px;height:25px;border-radius:4px;background:{BLUE}}}.key i.y{{background:{YEL};border:1px solid {YB};border-radius:0;color:{INK};font:600 9px/11px Figtree,Helvetica,sans-serif;text-align:center;padding-top:1px}}'''


def web(data):
    body = ''
    for slug, name, _ in HOUSES:
        feed = f'{SITE}/{slug}.ics'
        g = 'https://calendar.google.com/calendar/r?cid=' + urllib.parse.quote(f'webcal://{feed}', safe='')
        n = notes(data[slug])
        body += f'''<section class="house" id="{slug}"><div class="hd"><h2>{name}</h2><div class="sub"><a class="btn2" href="webcal://{feed}">Subscribe on iPhone, Mac or Outlook</a><a class="btn2" href="{g}" target="_blank" rel="noopener">Add to Google Calendar</a></div></div>
<div class="ms">{''.join(month(y, m, data[slug]) for y, m in months())}</div>{f'<ul class="nt">{n}</ul>' if n else ''}</section>'''
    stamp = f'{NOW:%A, %B} {NOW.day} at {(NOW.hour - 1) % 12 + 1}:{NOW:%M} {"am" if NOW.hour < 12 else "pm"} Arizona time'
    return f'''<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>Showing calendar | ExceptionalBNB</title>
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow"><meta http-equiv="refresh" content="600">
<link rel="icon" href="/img/mark.png"><link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@700;800&family=Figtree:wght@400;500;600;700&display=swap" rel="stylesheet"><link rel="stylesheet" href="/style.css">
<style>.cal{{max-width:1240px;margin:0 auto;padding:34px max(4vw,16px) 60px}}.cal h1{{font-size:clamp(28px,3.4vw,40px);margin:0}}.cal p{{margin-top:8px;color:var(--mid)}}#st{{font-weight:600;color:var(--ink)}}#st.old{{background:#ffe08a;padding:10px 14px;border-radius:8px}}
{KEYCSS}.key{{margin-top:22px;font-size:15px;line-height:1.4}}.house{{margin-top:38px;padding-top:26px;border-top:1px solid var(--line)}}.hd{{display:flex;flex-wrap:wrap;gap:12px 20px;align-items:center;justify-content:space-between}}.hd h2{{margin:0;font-size:28px}}.sub{{display:flex;flex-wrap:wrap;gap:10px}}
.btn2{{display:inline-flex;align-items:center;min-height:44px;padding:0 16px;border:1.5px solid var(--blue);border-radius:9px;color:var(--blue);font-weight:600;font-size:15px;text-decoration:none}}.btn2:hover{{background:var(--pale)}}
.ms{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:22px 28px;margin-top:20px}}.ms svg{{width:100%;height:auto;font-family:Figtree,Helvetica,sans-serif}}.nt{{margin:14px 0 0;padding-left:20px;font-size:15px}}
@media(max-width:1000px){{.ms{{grid-template-columns:repeat(2,minmax(0,1fr))}}}}@media(max-width:640px){{.ms,.key{{grid-template-columns:minmax(0,1fr)}}.btn2{{width:100%;justify-content:center}}.sub{{width:100%}}}}</style></head><body>
<header><div class="in"><a class="brand" href="/index.html"><img src="/img/mark.png" alt=""><span>Exceptional<b>BNB</b></span></a><a class="tel" href="tel:+16029355815">602 935 5815</a></div></header>
<main class="cal"><h1>Showing calendar</h1><p id="st" data-t="{int(NOW.timestamp())}">Bookings last checked {stamp}.</p>
<p>New bookings can still come in, so please confirm with us before setting a showing.</p>{KEY}{body}
<p style="margin-top:34px;font-size:15px">This page is the most current view. Calendar apps refresh on their own schedule, and Google can take up to a day.</p></main>
<script>(function(){{var e=document.getElementById('st'),h=(Date.now()/1000-e.dataset.t)/3600;if(h>3){{e.className='old';e.textContent+=' That is more than '+Math.floor(h)+' hours ago, so please call us before relying on it.'}}}})()</script></body></html>'''


def feed(name, stays):
    z = lambda d, h: (datetime(d.year, d.month, d.day, tzinfo=AZ) + T(hours=h)).astimezone(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    arr = {s['a'] for s in stays}; dep = {s['b'] for s in stays}
    ev = []
    def add(uid, a, b, title, text, busy):
        ev.extend(['BEGIN:VEVENT', f'UID:{uid}@exceptionalbnb.com', f'DTSTAMP:{z(TODAY, NOW.hour)}', f'DTSTART:{a}', f'DTEND:{b}',
                   f'SUMMARY:{title}', f'DESCRIPTION:{text}', f'TRANSP:{"OPAQUE" if busy else "TRANSPARENT"}', 'END:VEVENT'])
    for s in stays:
        a, b = s['a'], s['b']
        add(s['uid'], z(a, s['ci']), z(b, s['co']), f'{name}: Booked', 'Guest in the house.', True)
        if b not in arr:
            if s['co'] > CHECKOUT:
                add(s['uid'] + '-out', z(b, s['co']), z(b, s['co'] + 1), f'{name}: Late checkout, ask us', 'Ask us what time works for a showing.', True)
            else:
                add(s['uid'] + '-out', z(b, s['co']), z(b, 16), f'{name}: Cleaning, showable from 4pm', "Guests can request late checkout, which we will deny if there is a showing.", True)
        if a not in dep and s['ci'] > 12:
            add(s['uid'] + '-in', z(a, 9), z(a, min(s['ci'], CHECKIN)), f'{name}: Arrival day, showable before {hr(min(s["ci"], CHECKIN))}', "Guests can request early check-in, which we will deny if there is a showing.", False)
    def fold(l):
        out = []
        while len(l) > 73:
            out.append(l[:73]); l = ' ' + l[73:]
        return out + [l]
    esc = lambda l: l.replace(', ', '\\, ') if l.startswith(('SUMMARY', 'DESCRIPTION')) else l
    head = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//ExceptionalBNB//Showings//EN', 'CALSCALE:GREGORIAN', 'METHOD:PUBLISH',
            f'X-WR-CALNAME:{name} showings', 'X-WR-TIMEZONE:America/Phoenix', 'REFRESH-INTERVAL;VALUE=DURATION:PT1H', 'X-PUBLISHED-TTL:PT1H']
    return '\r\n'.join(x for l in head + ev + ['END:VCALENDAR'] for x in fold(esc(l))) + '\r\n'


def printable(data, only=None):
    pages = ''
    for slug, name, _ in HOUSES:
        if only in (None, slug):
            pages += f'''<section><h1>{name}</h1><p>Guest bookings as of {NOW:%B} {NOW.day}, {NOW.year}. New ones can still come in, so please confirm with us before setting a showing.</p>{KEY}
<div class="g">{''.join(month(y, m, data[slug]) for y, m in months()[:6])}</div><ul>{notes(data[slug])}</ul></section>'''
    return f'''<!doctype html><meta charset="utf-8"><title>Showing calendar</title><style>@page{{size:8.5in 11in;margin:0}}*{{box-sizing:border-box;margin:0;-webkit-print-color-adjust:exact}}body{{font-family:Helvetica,Arial,sans-serif;color:{INK}}}
section{{width:816px;height:1055px;padding:30px 32px;break-after:page;overflow:hidden}}section:last-child{{break-after:auto}}h1{{font-size:25px}}p{{font-size:12px;color:{MUT};margin:4px 0 12px}}{KEYCSS}.key{{font-size:11px;line-height:1.35;margin-bottom:14px}}
.g{{display:grid;grid-template-columns:364px 364px;gap:12px 24px}}.g svg{{width:364px}}ul{{font-size:12px;padding-left:16px;margin-top:4px}}</style>{pages}'''


if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    data = fetch()                                    # raises before anything is written
    put = lambda f, t: open(os.path.join(out, f), 'w', newline='').write(t)
    put('index.html', web(data))
    for slug, name, _ in HOUSES:
        put(slug + '.ics', feed(name, data[slug]))
    if '--print' in sys.argv:
        put('print.html', printable(data))
        for slug, _, _ in HOUSES:
            put(f'print-{slug}.html', printable(data, slug))
    print('built', {k: len(v) for k, v in data.items()})
