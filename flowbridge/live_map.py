"""Autoplaying canvas animation of the fictional network (Phase 6 presentation layer).

Self-contained HTML/JS (no CDN): land outlines are decoded here from the bundled Natural Earth topojson,
projected in the browser with the Natural Earth projection, and animated with requestAnimationFrame.
Respects prefers-reduced-motion. Purely visual: every flow shown comes from synthetic data passed in.
"""
from functools import lru_cache
import json
from pathlib import Path
from .ui_theme import C

TOPO = Path(__file__).resolve().parents[1] / 'static' / 'world_110m.json'
LABEL_OFFSET = {'SG': (0, 24), 'GB': (-26, 0), 'DE': (30, 4), 'MY': (-34, 4), 'ID': (0, 22), 'PH': (22, 0), 'TH': (-24, 0)}
CITY = {'MY': 'Kuala Lumpur', 'SG': 'Singapore', 'TH': 'Bangkok', 'ID': 'Jakarta', 'PH': 'Manila', 'IN': 'Mumbai',
        'HK': 'Hong Kong', 'GB': 'London', 'DE': 'Frankfurt', 'US': 'New York', 'AU': 'Sydney', 'JP': 'Tokyo'}


@lru_cache(maxsize=1)
def land_rings(min_points=4, precision=1):
    """Decode the 'land' object of the topojson into rounded [lon, lat] rings (small islands dropped)."""
    topo = json.loads(TOPO.read_text(encoding='utf-8'))
    sx, sy = topo['transform']['scale']; tx, ty = topo['transform']['translate']
    arcs = []
    for arc in topo['arcs']:
        x = y = 0; pts = []
        for dx, dy in arc:
            x += dx; y += dy; pts.append((x * sx + tx, y * sy + ty))
        arcs.append(pts)

    def ring(indices):
        out = []
        for i in indices:
            pts = arcs[i] if i >= 0 else arcs[~i][::-1]
            out.extend(pts if not out else pts[1:])
        return out
    geoms = topo['objects']['land']
    geoms = geoms['geometries'] if geoms['type'] == 'GeometryCollection' else [geoms]
    rings = []
    for gm in geoms:
        polys = gm['arcs'] if gm['type'] == 'MultiPolygon' else [gm['arcs']] if gm['type'] == 'Polygon' else []
        for poly in polys:
            for r in poly:
                pts = ring(r)
                if len(pts) >= min_points and not any(abs(a[0] - b[0]) > 180 for a, b in zip(pts, pts[1:])):  # skip antimeridian-crossing rings
                    rings.append([[round(a, precision), round(b, precision)] for a, b in pts[::2] or pts])
    return rings


def _payload(g, df=None, route=None, outage=(), extra_nodes=None, mode='network', title=''):
    nodes = []
    for n, d in g.nodes(data=True):
        dx, dy = LABEL_OFFSET.get(d['country'], (0, 0)) if d['role'] == 'Endpoint' else (0, 0)
        nodes.append({'id': n, 'lat': d['lat'], 'lon': d['lon'], 'role': d['role'], 'dx': dx, 'dy': dy,
                      'label': CITY.get(d['country'], d['country']) if d['role'] == 'Endpoint' else (n if d['role'] != 'Gateway' else 'Nexus-style gateway')})
    flows = []
    if df is not None and len(df):
        vol = df.groupby(['source', 'destination']).size()
        top = vol.sort_values(ascending=False).head(70)
        mx = float(top.max())
        for (a, b), v in top.items():
            flows.append({'a': f'{a}-E', 'b': f'{b}-E', 'w': float(v) / mx})
    else:
        for a, b in g.edges:
            flows.append({'a': a, 'b': b, 'w': 0.35})
    return {'nodes': nodes, 'flows': flows, 'route': list(route or []), 'outage': list(outage), 'mode': mode, 'title': title,
            'colors': {k: C[k] for k in ('violet', 'violet_l', 'cyan', 'green', 'amber', 'red', 'text', 'muted')}}


def live_map_html(g, df=None, route=None, outage=(), height=520, mode='network', title='', caption=''):
    from html import escape
    # JSON inside <script>: escape '</' so no string value can close the script element.
    payload = json.dumps(_payload(g, df, route, outage, mode=mode, title=title)).replace('</', '<\\/')
    land = json.dumps(land_rings())
    label = escape(f"{title or 'Animated map of the fictional payment network'}. {caption}", quote=True)
    title = escape(title)
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html,body{{margin:0;padding:0;background:transparent;overflow:hidden;font-family:Inter,'Segoe UI',system-ui,sans-serif}}
#wrap{{position:relative;width:100%;height:{height}px;border-radius:16px;overflow:hidden;
 background:radial-gradient(900px 420px at 70% 0%,rgba(139,92,246,.16),transparent 60%),#070A1C;border:1px solid rgba(139,92,246,.22)}}
canvas{{position:absolute;inset:0;width:100%;height:100%}}
.hud{{position:absolute;color:{C['muted']};font-size:11px;letter-spacing:.06em}}
.hud b{{color:{C['text']};font-weight:600}}
.lg span{{display:inline-block;width:9px;height:9px;border-radius:50%;margin:0 6px 0 14px;vertical-align:middle}}
.tag{{position:absolute;right:14px;bottom:12px;padding:5px 10px;border-radius:999px;border:1px solid rgba(139,92,246,.3);
 background:rgba(14,19,48,.8);color:{C['text']};font-size:10.5px;font-weight:600;letter-spacing:.08em}}
</style></head><body><div id="wrap" role="img" aria-label="{label}">
<canvas id="land"></canvas><canvas id="fx"></canvas>
<div class="hud" style="left:16px;top:12px"><b>{title}</b></div>
<div class="hud lg" style="left:2px;bottom:12px"><span style="background:{C['violet_l']}"></span>Fictional bank<span style="background:{C['amber']}"></span>Correspondent hub
<span style="background:{C['cyan']};border-radius:2px;height:3px"></span>Simulated flow{"<span style='background:" + C['green'] + ";border-radius:2px;height:3px'></span>Selected route" if route else ''}</div>
<div class="tag">● SIMULATED · FICTIONAL NETWORK</div></div>
<script>
const P={payload}; const LAND={land};
const wrap=document.getElementById('wrap'), cl=document.getElementById('land'), cf=document.getElementById('fx');
const lc=cl.getContext('2d'), fc=cf.getContext('2d');
const reduce=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const R=Math.PI/180;
function ne(lon,lat){{const l=lon*R,p=lat*R,p2=p*p,p4=p2*p2;
 return [l*(0.8707-0.131979*p2+p4*(-0.013791+p4*(0.003971*p2-0.001529*p4))),
         p*(1.007226+p2*(0.015085+p4*(-0.044475+0.028874*p2-0.005916*p4)))];}}
let W,H,S,OX,OY,byId={{}};
function fit(){{const dpr=window.devicePixelRatio||1; W=wrap.clientWidth; H=wrap.clientHeight;
 for(const c of [cl,cf]){{c.width=W*dpr;c.height=H*dpr;c.getContext('2d').setTransform(dpr,0,0,dpr,0,0);}}
 const xs=[ne(-170,0)[0],ne(180,0)[0]], ys=[ne(0,80)[1],ne(0,-50)[1]];
 S=Math.min(W/(xs[1]-xs[0])*0.98, H/(ys[0]-ys[1])*0.96); OX=W/2-(xs[0]+xs[1])/2*S+W*0.02; OY=H/2+(ys[0]+ys[1])/2*S;
 P.nodes.forEach(n=>{{const q=ne(n.lon,n.lat); n.x=OX+q[0]*S; n.y=OY-q[1]*S; byId[n.id]=n;}});
 drawLand();}}
function proj(lon,lat){{const q=ne(lon,lat);return [OX+q[0]*S,OY-q[1]*S];}}
function drawLand(){{lc.clearRect(0,0,W,H);
 lc.strokeStyle='rgba(255,255,255,0.035)';lc.lineWidth=1;
 for(let lon=-180;lon<=180;lon+=30){{lc.beginPath();for(let lat=-60;lat<=80;lat+=5){{const p=proj(lon,lat);lat==-60?lc.moveTo(...p):lc.lineTo(...p);}}lc.stroke();}}
 for(let lat=-60;lat<=80;lat+=20){{lc.beginPath();for(let lon=-180;lon<=180;lon+=5){{const p=proj(lon,lat);lon==-180?lc.moveTo(...p):lc.lineTo(...p);}}lc.stroke();}}
 lc.fillStyle='#141B45';lc.strokeStyle='rgba(139,92,246,0.35)';lc.lineWidth=0.7;
 for(const ring of LAND){{if(ring.some(p=>p[1]<-60))continue;lc.beginPath();ring.forEach((p,i)=>{{const q=proj(p[0],p[1]);i?lc.lineTo(...q):lc.moveTo(...q);}});lc.closePath();lc.fill();lc.stroke();}}}}
function ctrl(a,b,k){{const mx=(a.x+b.x)/2,my=(a.y+b.y)/2,dx=b.x-a.x,dy=b.y-a.y;let cx=mx-dy*k,cy=my+dx*k; if(cy>my){{cx=mx+dy*k;cy=my-dx*k;}} return [cx,cy];}}
function bez(a,c,b,t){{const u=1-t;return [u*u*a.x+2*u*t*c[0]+t*t*b.x,u*u*a.y+2*u*t*c[1]+t*t*b.y];}}
const dim=(P.mode==='route')?0.35:1;
const flows=P.flows.map((f,i)=>({{...f,seed:(i*0.6180339)%1,n:1+Math.round(f.w*3)}}));
const route=P.route.map(id=>id);
function arc(a,b,k,color,width,alpha){{const c=ctrl(a,b,k);fc.beginPath();fc.moveTo(a.x,a.y);fc.quadraticCurveTo(c[0],c[1],b.x,b.y);
 fc.strokeStyle=color;fc.globalAlpha=alpha;fc.lineWidth=width;fc.stroke();fc.globalAlpha=1;return c;}}
function dot(x,y,r,color,a){{fc.globalAlpha=a;fc.fillStyle=color;fc.beginPath();fc.arc(x,y,r,0,7);fc.fill();fc.globalAlpha=1;}}
function frame(ms){{const t=reduce?0.35:ms/1000; fc.clearRect(0,0,W,H); fc.globalCompositeOperation='lighter';
 for(const f of flows){{const a=byId[f.a],b=byId[f.b]; if(!a||!b)continue; const col=f.w>0.45?P.colors.cyan:P.colors.violet;
  arc(a,b,0.2,col,5+f.w*6,(0.035+f.w*0.05)*dim); const c=arc(a,b,0.2,col,0.8+f.w*1.4,(0.25+f.w*0.45)*dim);
  if(!route.length||P.mode!=='route'){{for(let k=0;k<f.n;k++){{const s=(t*(0.07+f.w*0.11)+f.seed+k/f.n)%1;
   for(let j=0;j<5;j++){{const tt=Math.max(0,s-j*0.012);const q=bez(a,c,b,tt);dot(q[0],q[1],2.2-j*0.35,col,0.85-j*0.17);}}}}}}}}
 if(route.length>1){{let total=route.length-1;const s=reduce?1:(t*0.28)%1.25;
  for(let i=0;i<total;i++){{const a=byId[route[i]],b=byId[route[i+1]];if(!a||!b)continue;
   arc(a,b,0.22,P.colors.green,14,0.10);const c=arc(a,b,0.22,P.colors.green,3,0.95);
   const local=Math.min(1,Math.max(0,s*total-i)); if(local>0&&local<1){{for(let j=0;j<8;j++){{const q=bez(a,c,b,Math.max(0,local-j*0.02));dot(q[0],q[1],5-j*0.5,j?P.colors.green:'#ffffff',1-j*0.11);}}}}}}}}
 fc.globalCompositeOperation='source-over';
 for(const n of P.nodes){{ if(P.outage.includes(n.id)){{fc.strokeStyle=P.colors.red;fc.lineWidth=3;fc.beginPath();fc.moveTo(n.x-8,n.y-8);fc.lineTo(n.x+8,n.y+8);fc.moveTo(n.x+8,n.y-8);fc.lineTo(n.x-8,n.y+8);fc.stroke();continue;}}
  const hub=n.role!=='Endpoint', col=n.role==='Gateway'?P.colors.green:hub?P.colors.amber:P.colors.violet_l, onRoute=route.includes(n.id);
  const pulse=reduce?0.5:(t*0.6+(n.x%7)/7)%1;
  dot(n.x,n.y,(hub?9:6)+pulse*(hub?14:10),col,0.22*(1-pulse)); dot(n.x,n.y,hub?5:3.6,col,1);
  if(onRoute){{fc.strokeStyle=P.colors.green;fc.lineWidth=2;fc.beginPath();fc.arc(n.x,n.y,9,0,7);fc.stroke();}}
  if(n.role!=='Correspondent'){{fc.font='600 10px Inter,Segoe UI,sans-serif';fc.fillStyle=onRoute?'#fff':'rgba(232,234,248,0.78)';fc.textAlign='center';
   fc.fillText(n.label.toUpperCase(),n.x+(n.dx||0),n.y-(hub?13:10)+(n.dy||0));}} }}
 if(!reduce)requestAnimationFrame(frame);}}
fit(); new ResizeObserver(fit).observe(wrap); requestAnimationFrame(frame);
</script></body></html>"""
