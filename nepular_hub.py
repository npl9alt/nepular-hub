#!/usr/bin/env python3
"""Nepular Hub, made by npl. Run: python nepular_hub.py  (no pip installs)
The badge graph needs an Open Cloud API key with Inventory: Read."""
import json, os, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("PORT", 8765))
MY_KEY = os.environ.get("ROBLOX_API_KEY", "")

def badge_page(uid, token, key):
    params = {"filter": "badges=true", "maxPageSize": 100}
    if token:
        params["pageToken"] = token

    req = urllib.request.Request(
        f"https://apis.roblox.com/cloud/v2/users/{int(uid)}/inventory-items?{urllib.parse.urlencode(params)}",
        headers={"x-api-key": key}
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        print(f"[BADGE API ERROR] {e.code}")
        messages = {
            401: "API key rejected",
            403: "Inventory is private or key lacks Inventory: Read",
            429: "Rate limited"
        }
        return {
            "error": messages.get(e.code, f"Roblox returned {e.code}"),
            "retry": e.code == 429
        }
    except (OSError, ValueError) as e:
        print(f"[BADGE REQUEST ERROR] {e}")
        return {"error": "Could not reach Roblox"}

def call(url, body=None):
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode() if body else None,
        headers={
            "Content-Type": "application/json",
            "User-Agent": "profile-lookup"
        }
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        print(f"[API ERROR] {e.code} - {url}")
        return None
    except (OSError, ValueError) as e:
        print(f"[REQUEST ERROR] {url}: {e}")
        return None

def date(value):
    try:
        if isinstance(value, (int, float)):
            d = datetime.fromtimestamp(value)
        else:
            d = datetime.fromisoformat(value[:10])
        return f"{d:%B} {d.day}, {d.year}"
    except (TypeError, ValueError, OSError):
        return None

def cloud_user(uid):
    key = (os.environ.get("ROBLOX_API_KEY") or MY_KEY).strip()
    req = urllib.request.Request(f"https://apis.roblox.com/cloud/v2/users/{uid}", headers={"x-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.load(r)
    except (OSError, ValueError):
        return {}

def lookup(name):
    found = call("https://users.roblox.com/v1/usernames/users", {"usernames": [name]})
    if not found or not found.get("data"):
        return {"error": "Could not find that user (or Roblox is not responding)"}
    uid = found["data"][0]["id"]
    urls = {
        "user": f"https://users.roblox.com/v1/users/{uid}",
        "friends": f"https://friends.roblox.com/v1/users/{uid}/friends/count",
        "followers": f"https://friends.roblox.com/v1/users/{uid}/followers/count",
        "following": f"https://friends.roblox.com/v1/users/{uid}/followings/count",
        "hat": f"https://inventory.roblox.com/v1/users/{uid}/items/Asset/102611803/is-owned",
        "sign": f"https://inventory.roblox.com/v1/users/{uid}/items/Asset/1567446/is-owned",
        "inv": f"https://inventory.roblox.com/v1/users/{uid}/can-view-inventory",
        "limiteds": f"https://inventory.roblox.com/v1/users/{uid}/assets/collectibles?limit=100",
        "rolimons": f"https://api.rolimons.com/players/v1/playerinfo/{uid}",
        "games": f"https://games.roblox.com/v2/users/{uid}/games?accessFilter=Public&limit=50",
        "groups": f"https://groups.roblox.com/v1/users/{uid}/groups/roles",
        "names": f"https://users.roblox.com/v1/users/{uid}/username-history?limit=100&sortOrder=Desc",
        "favs": f"https://games.roblox.com/v2/users/{uid}/favorite/games?limit=100",
        "social": f"https://accountinformation.roblox.com/v1/users/{uid}/promotion-channels",
        "head": f"https://thumbnails.roblox.com/v1/users/avatar-headshot?userIds={uid}&size=150x150&format=Png",
    }
    with ThreadPoolExecutor() as pool:
        r = dict(zip(urls, pool.map(call, urls.values())))
    presence = call("https://presence.roblox.com/v1/presence/users", {"userIds": [uid]})
    p = (presence or {}).get("userPresences") or [{}]
    p = p[0]
    user, roli = r["user"] or {}, r["rolimons"] or {}

    def count(key):
        return (r[key] or {}).get("count")

    def size(key, total=len):
        data = (r[key] or {}).get("data")
        return None if data is None else total(data)

    inv = (r["inv"] or {}).get("canView")
    limiteds = size("limiteds")
    rap = roli.get("rap")
    if rap is not None and limiteds is not None:
        more = "+" if r["limiteds"].get("nextPageCursor") else ""
        rap = f"{rap:,} ({limiteds}{more} limiteds)"
    head = (r["head"] or {}).get("data") or [{}]
    status = {0: "Offline", 1: "Online", 2: "In game", 3: "In Studio", 4: "Invisible"}
    age = None
    if user.get("created"):
        born = datetime.fromisoformat(user["created"][:10])
        now = datetime.now()
        months = (now.year - born.year) * 12 + now.month - born.month - (now.day < born.day)
        age = {"days": (now - born).days, "months": months}
    games = (r["games"] or {}).get("data")
    groups = (r["groups"] or {}).get("data")
    names = (r["names"] or {}).get("data")
    cloud = cloud_user(uid)
    owned = (r["hat"], r["sign"])
    verified = True if True in owned else None if None in owned else False
    social = cloud.get("socialNetworkProfiles") or r["social"]
    links = None if social is None else [f"{k}: {v}" for k, v in social.items() if v and k != "visibility"]
    favs = (r["favs"] or {}).get("data")
    rap_number = roli.get("rap")
    items = (r["limiteds"] or {}).get("data")
    if rap_number is None and items is not None:
        rap_number = sum(i.get("recentAveragePrice") or 0 for i in items)
    return {
        "links": links,
        "age": age,
        "bio": user.get("description") or cloud.get("about", user.get("description")),
        "facts": {"favs": None if favs is None else len(favs), "rap": rap_number, "links": None if links is None else len(links), "same": None if not user else user["name"].lower() == user["displayName"].lower(), "friends": count("friends"), "groups": None if groups is None else len(groups),
                  "hat": verified},
        "lists": [
            ["Public social links", links],
            ["Favorite games", None if favs is None else [g["name"] for g in favs]],
            ["Username history", None if names is None else [n["name"] for n in names]],
            ["Display name history", ["Roblox has no public data for this"]],
            ["Communities and roles", None if groups is None else
                [f"{g['group']['name']}: {g['role']['name']}" for g in groups]],
            ["Created games", None if games is None else
                [f"{g['name']}: {g.get('placeVisits', 0):,} visits" for g in games]],
        ],
        "id": uid,
        "name": user.get("name", name),
        "display": user.get("displayName", name),
        "head": head[0].get("imageUrl"),
        "rows": [
            ["Friends", count("friends")],
            ["Followers", count("followers")],
            ["Following", count("following")],
            ["ID", uid],
            ["Verified (hat/sign)", None if verified is None else str(verified)],
            ["Inventory", None if inv is None else "Public" if inv else "Private"],
            ["RAP", rap],
            ["Value", None if roli.get("value") is None else f"{roli['value']:,}"],
            ["Visits", size("games", lambda d: sum(g.get("placeVisits", 0) for g in d))],
            ["Created", date(user.get("created"))],
            ["Last known game", p.get("lastLocation") if p.get("userPresenceType") == 2 else roli.get("last_location")],
            ["Last online", date(roli.get("last_online"))],
            ["Groups", size("groups")],
            ["Status", status.get(p.get("userPresenceType"))],
        ],
    }

PAGE = r"""<!doctype html><meta charset="utf-8"><title>Nepular Hub</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 54 54' fill='none' stroke='%2322e6ff' stroke-width='4'%3E%3Crect width='54' height='54' rx='12' fill='%2304080a' stroke='none'/%3E%3Ccircle cx='27' cy='27' r='18'/%3E%3Cpath d='M21 36V19l12 17V19'/%3E%3C/svg%3E">
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{--a:#22e6ff;--dim:#6f8a93;--line:#16333a}
body{margin:0;background:radial-gradient(circle at 50% -10%,#0d2a30,#04080a 60%) fixed;color:#d5eee8;font:14px/1.6 ui-monospace,Consolas,monospace;overflow-x:hidden}
main{max-width:760px;margin:auto;padding:28px 20px;position:relative}
.orb{position:fixed;opacity:.18;pointer-events:none;animation:float 9s ease-in-out infinite}
.orb svg{display:block;animation:spin 22s linear infinite;fill:none;stroke:var(--a);stroke-width:1.5}
@keyframes spin{to{transform:rotate(360deg)}}@keyframes float{50%{translate:0 -28px}}
@media(prefers-reduced-motion:reduce){.orb,.orb svg{animation:none}}
.brand{display:flex;align-items:center;gap:14px}h1{margin:0;font-size:26px;letter-spacing:.25em;text-transform:uppercase}
small,.dim,dt{color:var(--dim)}
form{display:flex;gap:10px;margin-top:22px}
input{font:inherit;color:inherit;background:transparent;border:0;border-bottom:1px solid var(--line);padding:8px 2px;outline:0}
input:focus{border-color:var(--a)}#n{flex:1}
button{font:inherit;letter-spacing:.2em;background:transparent;color:var(--a);border:1px solid var(--a);border-radius:99px;padding:8px 22px;cursor:pointer}
button:hover{background:var(--a);color:#04080a}
header{display:flex;gap:18px;align-items:center;margin-top:28px}header img{width:92px;height:92px;border-radius:50%;box-shadow:0 0 0 1px var(--a),0 0 30px #22e6ff55}
h2{margin:0;font-size:24px}h3{font-size:12px;letter-spacing:.2em;text-transform:uppercase;color:var(--a);margin:26px 0 6px}
a{color:var(--a)}dl{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:14px}dd{margin:0;font-size:16px}
details{border-bottom:1px solid var(--line);padding:8px 0}summary{cursor:pointer}
.big{font-size:56px;line-height:1.1;color:var(--a)}
.meter{height:6px;border-radius:9px;background:var(--line);overflow:hidden}.meter i{display:block;height:100%;background:linear-gradient(90deg,#4a6bff,#ff3b5c)}
canvas{width:100%;height:340px}footer{margin-top:40px;text-align:center;color:var(--dim)}
body::before{content:"";position:fixed;inset:0;pointer-events:none;background:linear-gradient(#22e6ff0a 1px,transparent 1px) 0 0/100% 32px,linear-gradient(90deg,#22e6ff0a 1px,transparent 1px) 0 0/32px 100%}
body::after{content:"";position:fixed;left:0;right:0;top:0;height:2px;background:#22e6ff55;box-shadow:0 0 18px #22e6ff;pointer-events:none;animation:sweep 7s linear infinite}
@keyframes sweep{to{transform:translateY(100vh)}}
@media(prefers-reduced-motion:reduce){body::after{display:none}}
h3::before{content:"// "}#out{white-space:pre-line;overflow-wrap:anywhere}
header{padding:16px;border:1px solid var(--line);background:linear-gradient(var(--a),var(--a)) 0 0/18px 1px no-repeat,linear-gradient(var(--a),var(--a)) 0 0/1px 18px no-repeat,linear-gradient(var(--a),var(--a)) 100% 100%/18px 1px no-repeat,linear-gradient(var(--a),var(--a)) 100% 100%/1px 18px no-repeat,#06151988}
dt{font-size:11px;text-transform:uppercase;letter-spacing:.15em}dl div{border-left:2px solid var(--line);padding-left:10px}
summary::marker{color:var(--a)}
#gear{position:fixed;top:14px;right:14px;z-index:2;padding:4px 12px;font-size:20px;letter-spacing:0}
dialog{background:#06151a;color:#d5eee8;border:1px solid var(--a);max-width:420px;width:calc(100% - 64px);box-shadow:0 0 40px #22e6ff33}
dialog::backdrop{background:#000b}label input{accent-color:var(--a)}
body.still .orb,body.still .orb svg{animation:none}body.still::after{display:none}
:root{--a:#22e6ff;--p:#a855f7;--r:#ff3b6b;--line:#3b2366;--dim:#9a8fc0}
body{background:radial-gradient(circle at 10% 0,#3a0f6b88,transparent 45%),radial-gradient(circle at 95% 20%,#6b0f2e77,transparent 40%),radial-gradient(circle at 50% 110%,#06566b88,transparent 50%),#07040f fixed;color:#eee9ff}
main{max-width:920px}h1{background:linear-gradient(90deg,var(--a),var(--p),var(--r));-webkit-background-clip:text;background-clip:text;color:transparent}
h3{color:var(--p)}.orb:nth-of-type(2) svg{stroke:var(--p)}.orb:nth-of-type(3) svg{stroke:var(--r)}
.brand{justify-content:center;flex-direction:column;text-align:center}
form#f{background:#120a24cc;border:1px solid var(--line);border-radius:99px;padding:8px 8px 8px 24px}#n{border:0}
button{border-color:var(--p);color:#eee9ff}button:hover{background:linear-gradient(90deg,var(--p),var(--r));color:#fff}
header,.duo>div,.why>div,dl,details{background:#120a24cc;border:1px solid var(--line);border-radius:14px;padding:14px 18px}
details{margin-bottom:8px}.duo,.why{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px;margin-top:20px}
.duo h3{margin-top:0}.why h3{margin-top:0}.duo>div:first-child .big{color:var(--a)}.duo>div:last-child .big{color:var(--r)}
.meter i{background:linear-gradient(90deg,var(--a),var(--p),var(--r));transition:width .6s}
dialog{background:linear-gradient(#150b2b,#0b0616) padding-box,linear-gradient(135deg,var(--a),var(--p),var(--r)) border-box;border:2px solid transparent;border-radius:20px;padding:28px;box-shadow:0 0 60px #a855f766}
dialog::backdrop{background:#05020bdd;backdrop-filter:blur(6px)}
dialog[open]{animation:pop .25s ease-out}@keyframes pop{from{opacity:0;transform:scale(.94)}}
.step h2{font-size:20px;margin:6px 0 18px}.step:not([hidden]){animation:slide .25s ease-out}@keyframes slide{from{opacity:0;transform:translateX(24px)}}
.opt{display:block;width:100%;text-align:left;letter-spacing:0;border-radius:12px;margin:10px 0;padding:14px 18px;border-color:var(--line);background:#1a0f33}
.opt:hover,.opt:focus-visible{border-color:var(--a);transform:translateX(4px)}
.bar{height:4px;background:var(--line);border-radius:9px;margin-bottom:18px;overflow:hidden}.bar i{display:block;height:100%;background:linear-gradient(90deg,var(--a),var(--p),var(--r));transition:width .3s}
#legal{text-align:center}#legal small{color:var(--r);letter-spacing:.3em}
@media(prefers-reduced-motion:reduce){dialog[open],.step{animation:none!important}}
</style>
<div class="orb" style="top:8%;left:4%"><svg width="130" height="130"><polygon points="65,4 118,35 118,95 65,126 12,95 12,35"/><circle cx="65" cy="65" r="30" stroke-dasharray="8 8"/></svg></div>
<div class="orb" style="top:45%;right:4%;animation-delay:-3s"><svg width="180" height="180"><circle cx="90" cy="90" r="80" stroke-dasharray="40 14"/><circle cx="90" cy="90" r="55" stroke-dasharray="4 10"/><path d="M90 0V40M90 140V180M0 90H40M140 90H180"/></svg></div>
<div class="orb" style="bottom:6%;left:10%;animation-delay:-6s"><svg width="90" height="90"><rect x="18" y="18" width="54" height="54"/><rect x="18" y="18" width="54" height="54" transform="rotate(45 45 45)"/></svg></div>
<main>
<div class="brand"><svg width="54" height="54" viewBox="0 0 54 54" fill="none" stroke="#22e6ff" stroke-width="3"><circle cx="27" cy="27" r="17"/><ellipse cx="27" cy="27" rx="26" ry="8" transform="rotate(-25 27 27)"/><path d="M21 35V20l12 15V20"/></svg>
<div><h1>Nepular Hub</h1><small>account recon // public data only</small></div></div>
<form id="f"><input id="n" placeholder="target username" required><button>SCAN</button></form>
<button id="gear" type="button" aria-label="Settings" title="Settings">&#9881;</button>
<dialog id="set"><form method="dialog"><h3>Settings</h3><label><input type="checkbox" id="anim" checked> Animations</label><br><label><input type="checkbox" id="useq" checked> Ask questions before each scan</label><br><button>DONE</button></form></dialog>
<dialog id="quiz"><div class="bar"><i id="prog"></i></div><section class="step"><small>QUESTION 1 OF 3</small><h2>How did you run into them?</h2><button type="button" class="opt" data-v="0,0">Just normal playing</button><button type="button" class="opt" data-v="3,15">Showed up right after someone got banned or left</button><button type="button" class="opt" data-v="1,10">Someone reported or accused them</button><button type="button" class="opt" data-v="0,0">Not sure</button></section><section class="step"><small>QUESTION 2 OF 3</small><h2>How good are they compared to their account?</h2><button type="button" class="opt" data-v="-1,-5">About what you would expect</button><button type="button" class="opt" data-v="3,12">Way too good for it</button><button type="button" class="opt" data-v="0,0">Haven't seen them play</button></section><section class="step"><small>QUESTION 3 OF 3</small><h2>Do they act or talk like someone you know?</h2><button type="button" class="opt" data-v="-2,-5">No</button><button type="button" class="opt" data-v="2,6">A little</button><button type="button" class="opt" data-v="4,12">Very much</button><button type="button" class="opt" data-v="0,0">Not sure</button></section><p><button type="button" id="back">BACK</button> <button type="button" id="cancel">CANCEL</button></p></dialog>
<dialog id="legal"><small>RESTRICTED ACCESS</small><h2>Property of Youth TSW</h2><p>Nepular Hub was made by npl and belongs to Youth TSW. Do not use, copy or share it without permission.</p><p class="dim">Scores are estimates from public data, not proof. Do not use them to harass anyone.</p><button id="agree">I HAVE PERMISSION</button></dialog>
<div id="out" role="status"></div>
<div id="score"></div>
<p id="note" class="dim" role="status"></p>
<canvas id="c" hidden></canvas>
<footer>credits: made by npl</footer>
</main>
<script>
let run=0;
const $=id=>document.getElementById(id);
const el=(tag,text,parent)=>{const e=document.createElement(tag);if(text!=null)e.textContent=text;parent.append(e);return e};
async function badges(id,mine){
  let token='',dates=[],tries=0;
  do{
    const d = await (await fetch('/badges?' + new URLSearchParams({id, token}))).json();
    if(mine!==run) return null;
    if(d.retry&&tries++<6){await new Promise(s=>setTimeout(s,5000*tries));continue}
    if(d.error){$('note').textContent='Badge graph: '+d.error;return null}
    for(const i of d.inventoryItems||[]) if(i.addTime) dates.push(Date.parse(i.addTime));
    token=d.nextPageToken||'';tries=0;
    $('note').textContent='Loading badges: '+dates.length;
  }while(token||tries);
  dates.sort((a,b)=>a-b);
  $('note').textContent=dates.length?`${dates.length} badges. Bands mark 14+ days with no new badge.`:'No badges found';
  if(dates.length) draw(dates);
  return dates;
}
function draw(d){
  const c=$('c');c.hidden=false;
  const g=c.getContext('2d'),s=devicePixelRatio||1,W=c.clientWidth,H=340,T=56,B=264;
  c.width=W*s;c.height=H*s;g.scale(s,s);g.font='11px monospace';
  const lo=d[0],now=Date.now(),x=t=>36+(t-lo)/Math.max(1,now-lo)*(W-52),y=n=>B-n/d.length*(B-T);
  let above=0,below=0;
  [...d,now].forEach((t,i)=>{
    if(!i) return;
    const days=Math.floor((t-d[i-1])/864e5);if(days<14) return;
    const k=Math.min(1,(days-14)/236),hue=240+120*k; // 14d = blue (240), 250d+ = red (360)
    const a=x(d[i-1]),w=Math.max(2,x(t)-a);
    g.fillStyle=`hsl(${hue} 90% 60% / .25)`;g.fillRect(a,T,w,B-T);
    g.fillStyle=`hsl(${hue} 95% 70%)`;g.textAlign='center';
    g.fillText(days+'d',a+w/2,k<.5?T-6-(above++%4)*12:B+14+(below++%4)*12);
  });
  g.textAlign='left';g.fillStyle='#6f8a93';g.fillText(d.length,0,T+4);g.fillText(0,0,B);
  for(let yr=new Date(lo).getFullYear()+1;yr<=new Date().getFullYear();yr++) g.fillText(yr,x(new Date(yr,0,1))-12,H-4);
  g.fillStyle='#22e6ff';d.forEach((t,i)=>g.fillRect(x(t)-1.5,y(i+1)-1.5,3,3));
}
// under 100 = 30, 100..200 = 25 down to 15, 200..400 = 15 down to 0
const countPoints=n=>n<100?30:n<=200?Math.round(25-(n-100)/10):Math.max(0,Math.round(15*(400-n)/200));
// extra suspicion signals, all uncapped into the total. dates must be sorted
function extras(d,dates,now=Date.now()){
  const D=864e5,out=[],add=(label,p,cap=Infinity)=>{p=Math.round(cap===Infinity?p/2:Math.min(cap,p));if(p>0)out.push([label,p,0])};
  const f=d.facts,followers=(d.rows.find(r=>r[0]==='Followers')||[])[1];
  const n=dates?dates.length:null;
  // most badges inside any window of `days`
  const best=days=>{let b=0,j=0;dates.forEach((t,i)=>{while(t-dates[j]>days*D)j++;b=Math.max(b,i-j+1)});return b};
  if(n){
    // main check: quiet before, much busier lately (90, 180 or 365 day window)
    let jump=0;
    for(const w of [90,180,365]){
      if(dates[0]>now-(w+365)*D) continue;
      const recent=dates.filter(t=>now-t<w*D).length;
      const before=dates.filter(t=>now-t>=w*D&&now-t<(w+365)*D).length*w/365;
      if(recent>=15) jump=Math.max(jump,12*Math.log2((recent+1)/(before+1)));
    }
    add('Came back after being quiet',jump,40);
    let gaps=0,dead=0;
    [...dates,now].forEach((t,i)=>{
      if(!i) return;
      const days=(t-dates[i-1])/D;
      if(days>=14) dead+=days;
      if(days>=30) gaps+=20*Math.pow(days/365,1.2);
    });
    add('Inactivity gaps (30d+)',gaps);
    add('Dead time',40*(dead/Math.max(365,(now-dates[0])/D)-.4));
    if(n>=20) add('Badge burst (30 days)',40*(best(30)/n-.25));
    const peak=best(365),recent=dates.filter(t=>now-t<365*D).length;
    if(peak>=50) add('Activity collapse',50*(.5-recent/peak));
    if(d.age) add('Sleeper start',10*((dates[0]-(now-d.age.days*D))/D-180)/365);
  }
  // mismatches: things that should grow together but did not
  if(n!=null&&f.friends!=null)
    add('Friends vs badges mismatch',Math.min(25,30*(Math.abs(Math.log10((f.friends+10)/(n+10)))-.5)));
  if(f.friends>=50){
    if(followers!=null) add('Friends but no followers',10*(1-followers/(f.friends*.05)));
    if(f.groups!=null) add('Friends but few communities',10*(1-f.groups/5));
  }
  if(out.length>=3) add('Combined warning signs',4*(out.length-2));
  return out;
}
// three combined formulas + reasons. a = effect on alt, s = effect on sus (+ toward, - against)
function verdict(d,dates,parts,rules,minus,now=Date.now(),quiz=[]){
  const D=864e5,f=d.facts,R=Object.fromEntries(d.rows),signs=[];
  const sign=(t,a,s)=>signs.push({t,a:a||0,s:s||0});
  const clamp=v=>Math.max(0,Math.min(1,v)),has=v=>v!=null;
  const n=dates?dates.length:null,followers=R['Followers'],following=R['Following'],visits=R['Visits'];
  // FORMULA 1, establishment: every metric saturates, so no single one can carry an account
  const metrics=[['account age (months)',d.age&&d.age.months,18,3],['badges',n,180,3],['friends',f.friends,120,2],
    ['communities',f.groups,10,1.5],['favorite games',f.favs,12,1],['followers',followers,30,1],['RAP',f.rap,1000,1],['game visits',visits,200,.5]];
  const level={};let sum=0,weight=0;
  for(const [name,v,k,w] of metrics){
    if(!has(v)) continue;
    const x=1-Math.exp(-v/k);level[name]=x;sum+=x*w;weight+=w;
    sign(`${x>.5?'Plenty of':'Very little'} ${name}: ${v}`,(.5-x)*w*8);
  }
  const established=weight?sum/weight:.5;
  // FORMULA 2, cross-check: compares every pair of the main metrics against each other
  const main=['account age (months)','badges','friends','communities','favorite games','followers'].filter(k=>k in level);
  const diffs=[],seen_low=new Set();
  main.forEach((p,i)=>main.slice(i+1).forEach(q=>{
    const gap=Math.abs(level[p]-level[q]),[hi,lo]=level[p]>level[q]?[p,q]:[q,p];
    diffs.push(Math.max(0,gap-.3));
    if(gap>.5&&!seen_low.has(lo)&&seen_low.add(lo)) sign(`High ${hi} but low ${lo}`,gap*8,gap*14);
  }));
  const mismatch=diffs.length?clamp(diffs.reduce((a,b)=>a+b,0)/diffs.length/.45):0;
  if(diffs.length&&mismatch<.2) sign('Stats all line up with each other',-7,-14);
  // FORMULA 3, timeline: warnings stack like probabilities and can never pass 100%
  let calm=1;
  const warn=(t,x,w)=>{x=clamp(x)*w;calm*=1-x;if(x>.05) sign(t,x*10,x*40)};
  if(n){
    const count=(from,to)=>dates.filter(t=>now-t>=from*D&&now-t<to*D).length;
    let jump=0;
    for(const w of [90,180,365]) if(dates[0]<now-(w+365)*D&&count(0,w)>=15)
      jump=Math.max(jump,Math.log2((count(0,w)+1)/(count(w,w+365)*w/365+1))/3.3);
    let longest=0,dead=0,best=0,j=0;
    [...dates,now].forEach((t,i)=>{if(!i)return;const g=(t-dates[i-1])/D;longest=Math.max(longest,g);if(g>=14)dead+=g});
    dates.forEach((t,i)=>{while(t-dates[j]>D)j++;best=Math.max(best,i-j+1)});
    const span=Math.max(365,(now-dates[0])/D);
    warn('Quiet, then suddenly active again',jump,.8);
    warn(`${best} badges inside one day`,n>=20?(best/n-.15)*3:0,.4);
    warn(`Longest gap was ${Math.round(longest)} days`,(longest-60)/500,.3);
    warn(`${Math.round(dead/span*100)}% of badge history is inactive`,(dead/span-.4)*2,.25);
    warn('Badges started long after the account was made',d.age?((dates[0]-(now-d.age.days*D))/D-180)/720:0,.25);
    if(jump<=0) sign('No sudden comeback',-3,-12);
    if(longest<60&&n>=20) sign('Badges earned steadily, no long gaps',-10,-16);
    if(n>=20&&best/n<.1) sign('Badges are spread out, not farmed in a day',-6,-10);
  }
  const timeline=1-calm;
  // the point checks and deductions
  for(const [l,p,max] of parts) if(max) sign(p?`${l} (+${p}/${max})`:`Passed: ${l}`,p?p*.6:-max*.4,0);
  for(const [l,p] of minus) sign(`${l} (-${p})`,-p*2,-p);
  // hidden categories: no points, only shown as signs
  if(/\d{3,}$/.test(d.name)) sign('Username ends in a string of numbers',7,3);
  const old=(d.lists.find(l=>l[0]==='Username history')||[])[1];
  if(old&&old.length) sign(`Changed username ${old.length} time(s)`,-5,old.length>2?8:0);
  if(/\b(alt|my main)\b/i.test(d.bio||'')) sign('Bio mentions an alt or main account',20,6);
  else if((d.bio||'').length>40) sign('Wrote a real bio',-6,-4);
  if(R['Inventory']==='Private') sign('Inventory is private',4,10);
  if(following===0) sign('Follows nobody',6,3);
  if(following>500) sign(`Follows ${following} accounts`,2,9);
  const seen=Date.parse(R['Last online']);
  if(seen) now-seen<7*D?sign('Online within the last week',-4,0):now-seen>180*D&&sign('Not online for 6+ months',6,4);
  if(visits>1000) sign('Made games that people actually visit',-12,-8);
  if(f.links) sign('Linked outside socials',-9,-7);
  if(R['Value']&&f.rap>5000) sign('Owns expensive limiteds',-12,-6);
  let qa=0,qs=0;
  for(const [t,x,y] of quiz){qa+=x;qs+=y;if(x||y) sign(t,x,y)}
  const pct=v=>Math.max(0,Math.min(100,Math.round(v)));
  const alt=pct(.65*rules+25*(1-established)+10*mismatch+qa);
  let sus=pct(60*timeline+30*mismatch+.1*rules+qs);
  // sus sits above alt, unless alt is low: then sus drops 10 and may go under
  sus=alt<35?pct(sus-10):Math.max(sus,pct(alt+5));
  const top=(key,dir)=>signs.filter(x=>x[key]*dir>0).sort((a,b)=>(b[key]-a[key])*dir).slice(0,3).map(x=>x.t);
  return {alt,sus,why:{'Why it could be an alt':top('a',1),'Why it might not be an alt':top('a',-1),
    'Why it is sus':top('s',1),'Why it is not sus':top('s',-1)},
    formulas:`Establishment ${Math.round(established*100)} / Cross-check ${Math.round(mismatch*100)} / Timeline ${Math.round(timeline*100)}`};
}
function score(d,dates){
  const box=$('score');box.textContent='';
  const f=d.facts,parts=[],m=d.age?d.age.months:null;
  const add=(label,value,max,points)=>{if(value!=null)parts.push([label,points(value),max])};
  // expected amount grows with account age, up to `full` at 4 years
  const short=(value,full,floor,max)=>Math.round(max*Math.max(0,1-value/Math.max(floor,full*Math.min(m,48)/48)));
  add('Account age',m,30,v=>v>=48?0:Math.round(60/(Math.floor(v/3)+2)));
  add('Same display and username',f.same,10,v=>v?10:0);
  add('Friends',f.friends,30,countPoints);
  add('Communities',m==null?null:f.groups,10,v=>short(v,20,2,10));
  add('Favorite games',m==null?null:f.favs,10,v=>short(v,50,3,10));
  add('No verified hat',f.hat,10,v=>v?0:10);
  add('Empty bio',d.bio,5,v=>v.trim()?0:5);
  add('Badges',dates?dates.length:null,30,countPoints);
  parts.push(...extras(d,dates));
  const max=parts.reduce((n,p)=>n+p[2],0),got=parts.reduce((n,p)=>n+p[1],0);
  if(!max){box.textContent='Not enough data for a score';return}
  const duo=el('div',null,box);duo.className='duo';const left=el('div',null,duo),right=el('div',null,duo);
  el('h3','Alt score',left);
  const big=el('div',null,left);big.className='big';
  const fill=el('i',null,el('div',null,left));fill.parentNode.className='meter';
  el('h3','Sus score',right);const susBig=el('div',null,right);susBig.className='big';const susFill=el('i',null,el('div',null,right));susFill.parentNode.className='meter';const why=el('div',null,box);why.className='why';
  const opts=el('p',null,box),plus=el('input',null,el('label','Roblox Plus badge on profile ',opts));plus.type='checkbox';
  const extra=el('input',null,el('label',' Social links you see ',opts));extra.type='number';extra.min=0;extra.style.width='60px';extra.value=f.links??'';
  const lines=el('div',null,box);
  const update=()=>{
    const links=Math.max(0,+extra.value||0),rich=f.rap>500,minus=[];
    if(plus.checked) minus.push(['Roblox Plus',3+(rich?1:0)+(links?1:0)]);
    if(rich) minus.push(['RAP over 500',2]);
    if(links) minus.push(['Social links',links]);
    const total=Math.max(0,Math.min(100,Math.round(got/max*100))-minus.reduce((n,p)=>n+p[1],0));
    const v=verdict(d,dates,parts,total,minus,Date.now(),quiz);
    big.textContent=v.alt+'/100';fill.style.width=v.alt+'%';susBig.textContent=v.sus+'/100';susFill.style.width=v.sus+'%';
    why.textContent='';lines.textContent='';
    for(const [title,list] of Object.entries(v.why)){
      const card=el('div',null,why);el('h3',title,card);
      for(const t of list.length?list:['nothing notable']) el('div','> '+t,card);
    }
    el('h3','Breakdown',lines);el('div',v.formulas,lines);
    el('div',`Suspicion points: ${got} of ${max} = ${Math.round(got/max*100)}% (before deductions)`,lines);
    for(const [l,p,mx] of parts) el('div',p?`[FLAG]  ${l}: +${p}${mx?'/'+mx:' extra'}`:`[CLEAR] ${l}: 0/${mx}`,lines).style.color=p?'#ffb454':'#6f8a93';
    for(const [l,p] of minus) el('div',`${l}: -${p}`,lines).style.color='#22e6ff';
    el('small',`Rough guess from ${parts.length} signals, not proof.`,lines);
  };
  plus.onchange=extra.oninput=update;update();
}
let quiz=[];
const start=e=>scan(e).catch(()=>{$('out').textContent='Request failed. The server may be waking up, try again.'});
$('f').onsubmit=e=>{e.preventDefault();if(!$('useq').checked){quiz=[];start(e);return}last=e;picked=[];show(0);$('quiz').showModal()};
const steps=[...document.querySelectorAll('.step')];
let at=0,picked=[],last;
function show(i){at=i;steps.forEach((x,k)=>x.hidden=k!==i);$('prog').style.width=(i+1)/steps.length*100+'%';$('back').hidden=!i}
for(const b of document.querySelectorAll('.opt')) b.onclick=()=>{
  picked[at]=['You said: '+b.textContent,...b.dataset.v.split(',').map(Number)];
  if(at<steps.length-1){show(at+1);return}
  quiz=picked.slice();$('quiz').close();start(last);
};
$('back').onclick=()=>show(at-1);
$('cancel').onclick=()=>$('quiz').close();
$('legal').oncancel=e=>e.preventDefault();
$('agree').onclick=()=>$('legal').close();
$('legal').showModal();
$('gear').onclick=()=>$('set').showModal();
for(const id of ['anim','useq']){
  try{$(id).checked=localStorage.getItem(id)!=='0'}catch{}
  $(id).onchange=()=>{try{localStorage.setItem(id,$(id).checked?'1':'0')}catch{}document.body.classList.toggle('still',!$('anim').checked)};
}
document.body.classList.toggle('still',!$('anim').checked);
async function scan(e){
  e.preventDefault();const mine=++run;$('c').hidden=true;$('note').textContent='';$('score').textContent='';
  const out=$('out');out.textContent='> resolving target...\n> querying public endpoints...';
  const d=await (await fetch('/lookup?name='+encodeURIComponent($('n').value.trim()))).json();
  if(mine!==run) return;
  if(d.error){out.textContent=d.error;return}
  out.textContent='';
  const h=el('header',null,out);if(d.head) el('img',null,h).src=d.head;
  const who=el('div',null,h);el('small','SUBJECT #'+d.id+' // scanned '+new Date().toISOString().slice(0,16).replace('T',' ')+' UTC',who);el('h2',d.display,who);
  const base='https://www.roblox.com/users/'+d.id;
  const a=el('a','@'+d.name,who);a.href=base+'/profile';a.target='_blank';
  if(d.age) el('div',`${d.age.days} days / ${d.age.months} months / ${(d.age.months/12).toFixed(1)} years old`,who).className='dim';
  const list=el('dl',null,out);
  for(const [k,v] of d.rows){const r=el('div',null,list);el('dt',k,r);el('dd',v??'unavailable',r)}
  el('h3','Description',out);el('div',d.bio==null?'unavailable':d.bio||'(empty)',out).style.whiteSpace='pre-wrap';
  el('h3','Intel',out);
  for(const [title,items] of d.lists){
    const box=el('details',null,out);el('summary',title+(items?' ('+items.length+')':''),box);
    for(const t of items?(items.length?items:['none']):['unavailable']) el('div',t,box);
  }
  const links=el('p',null,out);
  for(const [t,u] of [['Inventory','/inventory'],['Creations','/profile#!/creations']]){
    const l=el('a',t,links);l.href=base+u;l.target='_blank';l.style.marginRight='16px';
  }
  const dates=await badges(d.id,mine);if(mine===run)score(d,dates);
}
</script>"""

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path == "/":
            body, kind = PAGE.encode(), "text/html"
        elif url.path == "/lookup":
            name = urllib.parse.parse_qs(url.query).get("name", [""])[0]
            body, kind = json.dumps(lookup(name)).encode(), "application/json"
        elif url.path == "/badges":
            q = dict(urllib.parse.parse_qsl(url.query))
            key = MY_KEY.strip()
            if not q.get("id", "").isdigit():
                data = {"error": "Invalid user ID"}
            elif not key:
                data = {"error": "ROBLOX_API_KEY is missing on the server"}
            else:
                data = badge_page(q["id"], q.get("token"), key)
            body, kind = json.dumps(data).encode(), "application/json"
        else:
            return self.send_error(404)
        self.send_response(200)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass

if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"Open http://0.0.0.0:{PORT}  (Ctrl+C to stop)")
    server.serve_forever()
