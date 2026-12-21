"""رسوم متحركة HTML/Canvas/SVG تُعرض عبر streamlit.components.

كل رسم يأخذ قيمه من نتائج المحاكاة (بمقياس مصغّر للعرض) ويُوسم بوضوح
بأنه تمثيل متحرك وليس فيلماً لعملية حقيقية.
"""
from __future__ import annotations

import json

_BASE_CSS = """
<style>
 body{margin:0;font-family:Tajawal,Cairo,'Segoe UI',sans-serif;direction:rtl;background:transparent}
 .wrap{background:rgba(11,23,54,.55);border:1px solid rgba(148,163,184,.22);border-radius:14px;padding:10px}
 .bar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;font-size:13px;color:#cbd5e1;margin-bottom:6px}
 .bar button{font-family:inherit;border:1px solid #2ee6d6;background:rgba(46,230,214,.08);color:#2ee6d6;border-radius:8px;padding:3px 12px;cursor:pointer}
 .bar button:hover{background:#2ee6d6;color:#050b1f;box-shadow:0 0 14px rgba(46,230,214,.6)}
 .tag{background:rgba(148,163,184,.22);border-radius:6px;padding:1px 8px;font-size:12px}
 canvas{width:100%;display:block;border-radius:10px}
</style>
"""


def spinning_line_html(res: dict, height: int = 330) -> str:
    """خط الغزل الرطب: مضخة → مرشح → فوهة → حمام → بكرات السحب → غسل → تجفيف → لف.

    يُرسم على لوحة منطقية ثابتة (1000 × 330) تُكبَّر/تُصغَّر مع عرض الإطار، وتُعرض القيم المحسوبة
    في لوحة HTML أسفلها.
    """
    fb, fl, p = res["fiber"], res["flow"], res["params"]
    prof = res.get("profiles", {}).get("formation")
    coag = [float(x) for x in (prof["coagulation"][:40] if prof is not None else [1.0])]
    data = {
        "process": res["process"], "vt": fb["v_takeup"] * 60, "vf": fb["v_final"] * 60,
        "ss": fb["spin_stretch"], "dr": p["draw_ratio"], "coag": coag, "bathT": p["bath_temp"],
    }
    st_color = "#4ade80" if res["stability"]["score"] >= 70 else ("#fbbf24" if res["stability"]["score"] >= 40 else "#f87171")
    vals = [
        ("الضغط قبل الفوهة", f"{fl['p_before_abs']/1e5:.3f} bar(a)"), ("بعد الفوهة", f"{fl['p_after_abs']/1e5:.3f} bar(a)"),
        ("فرق الضغط", f"{fl['dp_capillary']/1e5:.3f} bar"), ("التدفق/ثقب", f"{fl['Q_hole']*6e7:.4f} mL/min"),
        ("سرعة الخروج v₀", f"{fb['v0']*60:.1f} m/min"), ("نسبة سحب الخيط", f"{fb['spin_stretch']:.2f}"),
        ("اللزوجة η₀", f"{res['solution']['eta0']:.3g} Pa·s"), ("الكثافة الطولية", f"{fb['dtex']:.2f} dtex"),
        ("القطر", f"{fb['diameter_um']:.1f} µm"), ("التخثر عند المخرج", f"{fb['coag_exit']*100:.0f} %"),
        ("المتانة", f"{fb['tenacity']:.2f} cN/dtex"),
        ("الاستقرار", f"<b style='color:{st_color}'>{res['stability']['score']:.0f} ({res['stability']['label']})</b>"),
    ]
    cells = "".join(f"<div class='v'><span>{k}</span><b>{v}</b></div>" for k, v in vals)
    return _BASE_CSS + f"""
<style>.vals{{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:6px;margin-top:8px;direction:rtl}}
.v{{background:rgba(255,255,255,.04);border:1px solid rgba(148,163,184,.22);border-radius:8px;padding:4px 8px;font-size:12px;display:flex;flex-direction:column}}
.v span{{color:#94a3b8}} .v b{{direction:ltr;text-align:right;color:#e6f1ff}}</style>
<div class="wrap">
 <div class="bar">
  <button id="pp">⏸ إيقاف مؤقت</button>
  <label>سرعة العرض <input id="spd" type="range" min="0.1" max="3" step="0.1" value="1"></label>
  <span class="tag">تمثيل متحرك: السرعات والألوان مأخوذة من نتائج المحاكاة بمقياس مصغّر</span>
 </div>
 <canvas id="cv"></canvas>
 <div class="vals">{cells}</div>
</div>
<script>
const D = {json.dumps(data)};
const LW = 1000, LH = {height};
const cv = document.getElementById('cv'); const ctx = cv.getContext('2d');
let sc = 1;
function fit(){{ const w = cv.clientWidth; sc = w / LW; cv.style.height = (LH*sc) + 'px';
  cv.width = w * devicePixelRatio; cv.height = LH * sc * devicePixelRatio;
  ctx.setTransform(sc*devicePixelRatio,0,0,sc*devicePixelRatio,0,0); }}
fit(); window.addEventListener('resize', fit);
let run = true, speed = 1, t = 0;
document.getElementById('pp').onclick = e => {{ run = !run; e.target.textContent = run ? '⏸ إيقاف مؤقت' : '▶ استكمال'; }};
document.getElementById('spd').oninput = e => speed = parseFloat(e.target.value);
const dope = D.process === 'viscose' ? [217,119,6] : [37,99,235];
const fiber = [230,252,255];
function mix(a,b,f){{ return `rgb(${{Math.round(a[0]+(b[0]-a[0])*f)}},${{Math.round(a[1]+(b[1]-a[1])*f)}},${{Math.round(a[2]+(b[2]-a[2])*f)}})`; }}
function label(txt,x,y,c='#e6f1ff',s=15,al='center'){{ ctx.fillStyle=c; ctx.font=`${{s}}px Tajawal, sans-serif`; ctx.textAlign=al; ctx.fillText(txt,x,y); }}
function roller(x,y,r,ang){{ ctx.fillStyle='#1e2d55'; ctx.beginPath(); ctx.arc(x,y,r,0,7); ctx.fill(); ctx.strokeStyle='#7dd3fc'; ctx.lineWidth=2.5; ctx.stroke();
  ctx.beginPath(); ctx.moveTo(x,y); ctx.lineTo(x+r*Math.cos(ang), y+r*Math.sin(ang)); ctx.stroke(); }}
function draw(){{
  ctx.clearRect(0,0,LW,LH);
  const xs=60, xb0=200, xb1=560, xg=640, xg2=760, xw=860, xwind=960, yB=120;
  ctx.fillStyle=mix(dope,dope,0); ctx.globalAlpha=.85; ctx.fillRect(xs-30,40,60,70); ctx.globalAlpha=1;
  ctx.strokeStyle='#cbd5e1'; ctx.lineWidth=2; ctx.strokeRect(xs-30,40,60,70); label('خزان المحلول', xs, 30, '#cbd5e1', 14);
  roller(xs,140,15,t*0.05*speed); label('مضخة قياس', xs, 178, '#cbd5e1', 14);
  ctx.strokeStyle=mix(dope,dope,0); ctx.lineWidth=7; ctx.beginPath(); ctx.moveTo(xs,155); ctx.lineTo(xs,215); ctx.lineTo(xb0+20,215); ctx.lineTo(xb0+20,yB+8); ctx.stroke();
  ctx.fillStyle='#94a3b8'; ctx.fillRect(xb0-55,203,26,26); label('مرشح', xb0-42, 248, '#cbd5e1', 14);
  const bathTop=yB-10, bathBot=LH-30;
  const g=ctx.createLinearGradient(0,bathTop,0,bathBot); g.addColorStop(0,'rgba(14,165,233,.18)'); g.addColorStop(1,'rgba(14,165,233,.38)');
  ctx.fillStyle=g; ctx.fillRect(xb0-10,bathTop,(xb1-xb0)+40,bathBot-bathTop);
  ctx.strokeStyle='#38bdf8'; ctx.lineWidth=2; ctx.strokeRect(xb0-10,bathTop,(xb1-xb0)+40,bathBot-bathTop);
  label(D.process==='viscose' ? 'حمام الترسيب الحمضي (حمض + أملاح)' : 'ماء دافئ (قمع الشد) ثم حمام حمضي مخفف', (xb0+xb1)/2+10, LH-10, '#38bdf8', 15);
  label(`حرارة الحمام ${{D.bathT.toFixed(0)}} °C`, (xb0+xb1)/2+10, bathBot-10, '#38bdf8', 14);
  ctx.fillStyle='#a5b4cf'; ctx.fillRect(xb0+5,yB+8,30,10); label('فوهة الغزل', xb0+20, yB-18, '#e6f1ff', 15);
  const nF=5, steps=40;
  for(let k=0;k<nF;k++){{ const y0=yB+18+k*3, y1=yB+90+k*5;
    for(let i=0;i<steps;i++){{ const f=i/steps; const x=xb0+20+f*(xg-xb0-20);
      const y=y0+(y1-y0)*Math.sin(Math.PI*Math.min(f*1.6,1)/2)-(f>0.85?(f-0.85)/0.15*(y1-yB+5):0);
      const c=D.coag[Math.min(D.coag.length-1,Math.floor(f*D.coag.length))] ?? 1;
      ctx.strokeStyle=mix(dope,fiber,Math.min(1,c)); ctx.lineWidth=Math.max(1,4/Math.sqrt(1+f*Math.max(D.ss,0.2)));
      ctx.beginPath(); ctx.moveTo(x,y); ctx.lineTo(xb0+20+(f+1/steps)*(xg-xb0-20),y); ctx.stroke(); }} }}
  const L=xg-xb0-20;
  for(let k=0;k<16;k++){{ const ph=((t*speed*0.004*(1+Math.log10(1+D.vt))+k/16)%1);
    const f=Math.pow(ph, Math.max(0.35,1/Math.max(1,Math.sqrt(D.ss))));
    const x=xb0+20+f*L, y=yB+26+(k%5)*3+70*Math.sin(Math.PI*Math.min(f*1.6,1)/2)-(f>0.85?(f-0.85)/0.15*85:0);
    ctx.fillStyle='rgba(230,241,255,.75)'; ctx.beginPath(); ctx.arc(x,y,2.4,0,7); ctx.fill(); }}
  roller(xg,yB+8,20,t*0.06*speed*Math.log10(1+D.vt)); label('بكرة السحب', xg, yB-36, '#e6f1ff', 14); label(`${{D.vt.toFixed(0)}} m/min`, xg, yB-18, '#2ee6d6', 14);
  roller(xg2,yB+8,20,t*0.06*speed*Math.log10(1+D.vf)); label('السحب اللدن', xg2, yB+56, '#e6f1ff', 14); label(`×${{D.dr.toFixed(2)}}`, xg2, yB+74, '#2ee6d6', 14);
  ctx.strokeStyle='#94a3b8'; ctx.lineWidth=2; ctx.beginPath(); ctx.moveTo(xg+20,yB+8); ctx.lineTo(xwind-16,yB+8); ctx.stroke();
  ctx.fillStyle='rgba(56,189,248,.25)'; ctx.fillRect(xw-40,yB-12,40,40); ctx.strokeStyle='#38bdf8'; ctx.strokeRect(xw-40,yB-12,40,40); label('غسل', xw-20, yB-20, '#38bdf8', 14);
  ctx.fillStyle='rgba(251,146,60,.22)'; ctx.fillRect(xw+8,yB-12,34,40); ctx.strokeStyle='#fb923c'; ctx.strokeRect(xw+8,yB-12,34,40); label('تجفيف', xw+25, yB+50, '#fb923c', 14);
  roller(xwind,yB+8,16,t*0.05*speed); label('اللف', xwind, yB-20, '#e6f1ff', 14);
  if(run) t+=1;
  requestAnimationFrame(draw);
}}
draw();
</script>
"""


def process_flow_html(steps: list[str], color: str = "#2ee6d6", height: int = 150, vertical: bool = False) -> str:
    """مخطط تدفق متحرك: تضيء المراحل بالتتابع."""
    n = len(steps)
    period = max(n * 1.2, 4)
    boxes = []
    for i, s in enumerate(steps):
        delay = i * period / n
        boxes.append(f'<div class="st" style="animation-delay:{delay:.2f}s">{s}</div>')
        if i < n - 1:
            boxes.append(f'<div class="ar" style="animation-delay:{delay + period / n / 2:.2f}s">{"↓" if vertical else "←"}</div>')
    direction = "column" if vertical else "row"
    return f"""
<style>
 .fl{{display:flex;flex-direction:{direction};flex-wrap:wrap;align-items:center;justify-content:center;gap:6px;direction:rtl;
      font-family:Tajawal,Cairo,sans-serif;padding:8px}}
 .st{{border:2px solid {color};border-radius:12px;padding:8px 12px;background:rgba(11,23,54,.7);color:#e6f1ff;font-size:14px;
      animation:glow {period}s infinite;min-width:90px;text-align:center}}
 .ar{{color:{color};font-size:22px;animation:pulse {period}s infinite}}
 @keyframes glow{{0%,100%{{background:rgba(11,23,54,.7)}} 8%{{background:{color};color:#050b1f;transform:scale(1.06);box-shadow:0 0 18px {color}}} 20%{{background:rgba(11,23,54,.7);color:#e6f1ff;transform:scale(1)}}}}
 @keyframes pulse{{0%,100%{{opacity:.35}} 8%{{opacity:1}} 20%{{opacity:.35}}}}
</style>
<div class="fl">{''.join(boxes)}</div>
"""


def capillary_flow_html(r: list, u: list, info: dict, height: int = 260) -> str:
    """جسيمات تتحرك داخل قناة الفوهة بسرعة u(r) المحسوبة من النموذج الريولوجي."""
    data = {"r": [float(x) for x in r], "u": [float(x) for x in u], **info}
    return _BASE_CSS + f"""
<div class="wrap">
 <div class="bar"><span class="tag">توزيع السرعة محسوب من النموذج الريولوجي (السرعات مُطبّعة للعرض)</span>
  <label>سرعة العرض <input id="spd" type="range" min="0.1" max="3" step="0.1" value="1"></label></div>
 <canvas id="cv" height="{height}"></canvas>
</div>
<script>
const D = {json.dumps(data)};
const cv = document.getElementById('cv'), ctx = cv.getContext('2d');
function fit(){{ cv.width = cv.clientWidth*devicePixelRatio; cv.height={height}*devicePixelRatio; ctx.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0); }}
fit(); addEventListener('resize', fit);
let speed=1; document.getElementById('spd').oninput=e=>speed=parseFloat(e.target.value);
const R = D.r[D.r.length-1], umax = Math.max(...D.u);
function uAt(rr){{ rr=Math.abs(rr); for(let i=1;i<D.r.length;i++){{ if(D.r[i]>=rr){{ const f=(rr-D.r[i-1])/(D.r[i]-D.r[i-1]); return D.u[i-1]+(D.u[i]-D.u[i-1])*f; }} }} return 0; }}
const P = Array.from({{length:220}}, ()=>({{x:Math.random(), y:(Math.random()*2-1)}}));
function draw(){{
  const W=cv.clientWidth, H={height}, cy=H/2, hh=H*0.32, x0=W*0.08, x1=W*0.70;
  ctx.clearRect(0,0,W,H);
  ctx.fillStyle='#24345e'; ctx.fillRect(x0,cy-hh-12,x1-x0,12); ctx.fillRect(x0,cy+hh,x1-x0,12);
  ctx.fillStyle='rgba(217,119,6,.10)'; ctx.fillRect(x0,cy-hh,x1-x0,2*hh);
  for(const p of P){{ const u=uAt(p.y*R)/umax; p.x += 0.004*u*speed; if(p.x>1) p.x-=1;
     ctx.fillStyle=`hsl(${{200-160*u}},90%,62%)`; ctx.beginPath(); ctx.arc(x0+p.x*(x1-x0), cy+p.y*hh, 2.2,0,7); ctx.fill(); }}
  // مقطع السرعة
  const xp = W*0.80; ctx.strokeStyle='#2ee6d6'; ctx.lineWidth=2.5; ctx.beginPath();
  for(let i=-50;i<=50;i++){{ const yy=i/50; const uu=uAt(yy*R)/umax; const X=xp+uu*W*0.16, Y=cy+yy*hh; if(i===-50) ctx.moveTo(X,Y); else ctx.lineTo(X,Y); }}
  ctx.stroke(); ctx.strokeStyle='#94a3b8'; ctx.lineWidth=1; ctx.beginPath(); ctx.moveTo(xp,cy-hh); ctx.lineTo(xp,cy+hh); ctx.stroke();
  ctx.fillStyle='#e6f1ff'; ctx.font='12px Tajawal, sans-serif'; ctx.textAlign='center';
  ctx.fillText('مقطع السرعة u(r)', xp+W*0.08, cy-hh-16);
  ctx.fillText(`قطر القناة ${{(2*R*1e6).toFixed(0)}} µm  –  السرعة القصوى/المتوسطة = ${{(umax/D.vmean).toFixed(2)}}  –  ${{D.model}}`, (x0+x1)/2, H-10);
  requestAnimationFrame(draw);
}}
draw();
</script>
"""


def molecular_reaction_html(mode: str = "viscose", height: int = 260) -> str:
    """رسم توضيحي غير محسوب: سلاسل سليلوز تفقد مجموعات الزانثات (فسكوز) أو أيونات النحاس (كوبرو)."""
    grp = "#eab308" if mode == "viscose" else "#2563eb"
    grp_label = "مجموعة زانثات −O−CS₂⁻" if mode == "viscose" else "معقد النحاس Cu²⁺"
    attack = "H⁺" if mode == "viscose" else "H⁺ / ماء"
    return _BASE_CSS + f"""
<div class="wrap">
 <div class="bar"><button id="rs">↻ إعادة</button><span class="tag">رسم توضيحي غير محسوب – يمثّل الفكرة الكيميائية فقط</span>
  <span>● <b style="color:{grp}">{grp_label}</b> &nbsp; ● <b style="color:#f87171">{attack}</b> &nbsp; ● <b style="color:#2ee6d6">وحدة غلوكوز</b></span></div>
 <canvas id="cv" height="{height}"></canvas>
</div>
<script>
const cv=document.getElementById('cv'),ctx=cv.getContext('2d');
function fit(){{cv.width=cv.clientWidth*devicePixelRatio;cv.height={height}*devicePixelRatio;ctx.setTransform(devicePixelRatio,0,0,devicePixelRatio,0,0);}}
fit();addEventListener('resize',fit);
let G=[],I=[],t=0;
function reset(){{G=[];I=[];t=0;for(let c=0;c<3;c++)for(let i=0;i<14;i++)if(Math.random()<.55)G.push({{c,i,att:true,x:0,y:0,vx:0,vy:0}});
 for(let k=0;k<40;k++)I.push({{x:Math.random(),y:Math.random(),vx:(Math.random()-.5)*.004,vy:(Math.random()-.5)*.004}});}}
reset();document.getElementById('rs').onclick=reset;
function draw(){{const W=cv.clientWidth,H={height};ctx.clearRect(0,0,W,H);
 for(let c=0;c<3;c++){{const y=H*(0.25+0.25*c);ctx.strokeStyle='#2ee6d6';ctx.lineWidth=2;ctx.beginPath();
  for(let i=0;i<14;i++){{const x=W*0.06+i*W*0.064;ctx.moveTo(x+12,y);ctx.arc(x,y,12,0,7);if(i<13){{ctx.moveTo(x+12,y);ctx.lineTo(x+W*0.064-12,y);}}}}ctx.stroke();}}
 for(const p of I){{p.x+=p.vx;p.y+=p.vy;if(p.x<0||p.x>1)p.vx*=-1;if(p.y<0||p.y>1)p.vy*=-1;ctx.fillStyle='#f87171';ctx.beginPath();ctx.arc(p.x*W,p.y*H,3,0,7);ctx.fill();}}
 for(const g of G){{const bx=W*0.06+g.i*W*0.064,by=H*(0.25+0.25*g.c)-20;
  if(g.att){{g.x=bx;g.y=by;if(Math.random()<0.0025+t*0.00002){{g.att=false;g.vx=(Math.random()-.5)*1.5;g.vy=-1-Math.random();}}}}
  else{{g.x+=g.vx;g.y+=g.vy;}}
  ctx.fillStyle='{grp}';ctx.globalAlpha=g.att?1:Math.max(0,1-(by-g.y)/120);ctx.beginPath();ctx.arc(g.x,g.y,5,0,7);ctx.fill();ctx.globalAlpha=1;
  if(g.att){{ctx.strokeStyle='{grp}';ctx.beginPath();ctx.moveTo(bx,by+5);ctx.lineTo(bx,by+8);ctx.stroke();}}}}
 const left=G.filter(g=>g.att).length;ctx.fillStyle='#e6f1ff';ctx.font='13px Tajawal';ctx.textAlign='right';
 ctx.fillText(`المجموعات المتبقية: ${{left}} – السليلوز يُعاد تكوينه تدريجياً (سليلوز II)`,W-10,H-8);
 t++;requestAnimationFrame(draw);}}
draw();
</script>
"""
