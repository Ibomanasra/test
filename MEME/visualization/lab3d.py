"""غلاف HTML للمختبر ثلاثي الأبعاد: يجمع حزمة البيانات المحسوبة (lab_data) مع العارض (web/lab3d.js)."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

THREE_URL = "https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"


@lru_cache(maxsize=1)
def _js() -> str:
    return (Path(__file__).resolve().parent / "web" / "lab3d.js").read_text(encoding="utf-8")


def lab3d_html(lab: dict) -> str:
    data = json.dumps(lab, ensure_ascii=False).replace("</", "<\\/")
    cams = [("overview", "المختبر كاملاً"), ("chem", "أوعية التفاعل"), ("dope", "المحلول"), ("spin", "رأس الغزل"),
            ("bath", "حمام التجديد"), ("fiber", "الألياف")]
    cam_btns = "".join(f'<button class="cam" data-c="{k}">{v}</button>' for k, v in cams)
    return _CSS + f"""
<div class="lab">
 <div class="top">
  <div class="ttl"><b>مختبر MEME ثلاثي الأبعاد</b><span class="chip" id="proc"></span>
   <span class="pill idle" id="runst"><i></i><span>—</span></span></div>
  <div class="tools">
   <button id="runb">⏯ تشغيل / إيقاف</button><button id="next" disabled>التالي ⟵</button><button id="auto">🤖 تلقائي</button><button id="reset">↺ إعادة</button>
   <label class="sw"><input type="checkbox" id="free"> تجربة حرة</label>
   <select id="spd" aria-label="سرعة الزمن"><option value="0.25">0.25×</option><option value="0.5">0.5×</option><option value="1" selected>1×</option><option value="2">2×</option><option value="4">4×</option></select>
  </div>
 </div>
 <div class="main">
  <aside class="left"><div class="stages" id="stages"></div><div class="card" id="card"></div></aside>
  <section class="center">
   <div class="levels"><button class="lvb on" data-l="macro">🧪 عياني 3D</button><button class="lvb" data-l="micro">🔍 مجهري</button>
    <button class="lvb" data-l="mol">⚛️ جزيئي</button><button class="lvb" data-l="scope">🔬 المجهر</button><span class="sp"></span>{cam_btns}</div>
   <div class="view" id="view"><div class="lvwrap" id="lvwrap"><canvas id="lv"></canvas></div>
    <div class="scopeCtl" id="scopeCtl"><label>التكبير <input type="range" id="zoom" min="100" max="2000" step="50" value="600"> <b id="zv">600×</b></label>
     <select id="smode"><option value="section">مقطع عرضي</option><option value="surface">سطح الليف</option></select>
     <label><input type="checkbox" id="scmp"> مقارنة الفسكوز والكوبرو</label></div>
    <div class="hint">اسحب للتدوير · العجلة/القرص للتكبير · زر أيمن/Shift للتحريك · انقر على جهاز للتفاعل</div>
    <aside class="right" id="eqwrap"><button class="x" id="eqx" aria-label="إغلاق">✕</button><div class="card" id="eqp"><p class="mut">انقر على أي جهاز في المختبر لعرض عناصر التحكم والقياسات.</p></div></aside>
    <div class="toast" id="toast"></div><div class="sum" id="sum"></div></div>
   <div class="prog"><i id="prog"></i><span id="stu">0%</span></div>
   <div class="flowbox" id="flowbox"></div>
  </section>
 </div>
 <div class="hud">
  <div class="g"><h5>الحرارة</h5><canvas id="gT" width="200" height="150"></canvas></div>
  <div class="g"><h5>الضغط</h5><canvas id="gP" width="200" height="150"></canvas></div>
  <div class="g"><h5>اللزوجة η₀</h5><canvas id="gV" width="200" height="150"></canvas></div>
  <div class="g"><h5 id="gXl">—</h5><canvas id="gX" width="200" height="150"></canvas></div>
  <div class="ch"><h5 id="chL">—</h5><canvas id="chart"></canvas></div>
  <div class="lg"><h5>سجل أحداث المختبر</h5><div id="log"></div></div>
 </div>
 <div class="foot"><span id="mass"></span>
  <span class="leg"><i class="k1"></i> قيمة محسوبة من المحرك <i class="k2"></i> رسم/حركة توضيحية – الزمن مضغوط للعرض</span></div>
</div>
<script src="{THREE_URL}"></script>
<script>window.LAB = {data};</script>
<script>{_js()}</script>
"""


_CSS = """<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>
:root{--tq:#2ee6d6;--bl:#3b82f6;--gd:#e8c26a;--ink:#e6f1ff;--mu:#8aa4c8;--gl:rgba(16,30,66,.6);--ln:rgba(46,230,214,.18)}
*{box-sizing:border-box;min-width:0}
body{margin:0;font-family:Cairo,Tajawal,'Segoe UI',sans-serif;color:var(--ink);background:transparent;font-size:13.5px}
.lab{background:linear-gradient(180deg,#071230,#050b1f);border:1px solid var(--ln);border-radius:20px;padding:12px;display:flex;flex-direction:column;gap:10px}
.top{display:flex;flex-wrap:wrap;gap:8px;justify-content:space-between;align-items:center}
.ttl{display:flex;gap:8px;align-items:center}.ttl b{font-size:18px;background:linear-gradient(90deg,#fff,#b9fff8,#93c5fd);-webkit-background-clip:text;background-clip:text;color:transparent}
.chip{border:1px solid var(--ln);border-radius:999px;padding:2px 10px;font-size:12px;color:var(--mu)}
.pill{display:inline-flex;gap:6px;align-items:center;border-radius:999px;padding:3px 11px;font-size:12px;border:1px solid rgba(148,163,184,.4)}
.pill i{width:8px;height:8px;border-radius:50%;background:#94a3b8}.pill.run{color:#86efac;border-color:rgba(74,222,128,.5)}.pill.run i{background:#4ade80;box-shadow:0 0 8px #4ade80;animation:b 1s infinite}
.pill.done{color:#b9fff8;border-color:rgba(46,230,214,.5)}.pill.done i{background:var(--tq)}@keyframes b{50%{opacity:.3}}
.tools{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
button,select{font-family:inherit;font-size:13px;color:var(--ink);background:rgba(46,230,214,.07);border:1px solid rgba(46,230,214,.32);border-radius:10px;padding:6px 11px;cursor:pointer;transition:all .2s;min-height:36px}
button:hover:not(:disabled){background:rgba(46,230,214,.16);box-shadow:0 0 14px rgba(46,230,214,.35)}button:disabled{opacity:.4;cursor:default}
button.on{background:rgba(46,230,214,.22);border-color:var(--tq);color:#fff}
button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid var(--tq);outline-offset:2px}
.sw{display:inline-flex;gap:5px;align-items:center;font-size:13px}
.main{display:grid;grid-template-columns:minmax(0,250px) minmax(0,1fr);gap:10px}
.left{display:flex;flex-direction:column;gap:8px;max-height:700px;overflow:auto}
.right{position:absolute;z-index:4;top:10px;right:10px;width:min(260px,46%);max-height:calc(100% - 50px);overflow:auto;display:flex;flex-direction:column;gap:6px;
 background:rgba(6,14,38,.82);backdrop-filter:blur(10px);border:1px solid rgba(46,230,214,.3);border-radius:14px;box-shadow:0 12px 40px rgba(0,0,0,.5)}
.right .card{background:transparent;border:0}.right.hide{display:none}.right .x{position:absolute;left:6px;top:6px;min-height:26px;padding:2px 8px;font-size:12px;z-index:1}
.stages{display:flex;flex-direction:column;gap:4px}
.stg{display:flex;align-items:center;gap:8px;text-align:right;padding:3px 7px;min-height:28px;background:rgba(255,255,255,.03);border-color:rgba(148,163,184,.2)}
.stg .n{width:22px;height:22px;border-radius:50%;display:grid;place-items:center;border:1px solid rgba(148,163,184,.4);font-size:11px;flex:none}
.stg .t{flex:1;font-size:12.5px}.stg.on{border-color:var(--tq);box-shadow:0 0 12px rgba(46,230,214,.25)}.stg.on .n{background:var(--tq);color:#03121f}
.stg.ok .n{border-color:#4ade80;color:#4ade80}.stg.ok .n::after{content:''}
.card{background:var(--gl);border:1px solid var(--ln);border-radius:14px;padding:10px}
.card h3{margin:0 0 2px;font-size:15px}.card h4{margin:10px 0 4px;font-size:12.5px;color:var(--gd)}.sub{color:var(--mu);font-size:12px;direction:ltr;text-align:right}
.ba{display:grid;gap:4px;margin-top:6px}.ba div{background:rgba(255,255,255,.03);border-radius:8px;padding:5px 7px;font-size:12.5px}.ba span{display:block;color:var(--tq);font-size:11px}
.why{font-size:12.5px;color:#cfe3ff;margin:8px 0 0}
.acts{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:3px}.acts li{font-size:12.5px;padding:4px 6px;border-radius:7px;cursor:pointer;background:rgba(255,255,255,.03)}
.acts li.ok{color:#86efac}.acts li:hover{background:rgba(46,230,214,.1)}
.eqs div{font-size:12.5px;color:#b9fff8;direction:ltr;text-align:right;margin:2px 0}
.haz{margin-top:6px;font-size:12px;color:#fecaca;background:rgba(220,38,38,.12);border:1px solid rgba(248,113,113,.35);border-radius:8px;padding:5px 7px}
.center{display:flex;flex-direction:column;gap:6px}
.levels{display:flex;flex-wrap:wrap;gap:5px;align-items:center}.levels .sp{flex:1}.cam{font-size:12px;padding:4px 9px;min-height:30px}
.view{position:relative;height:560px;border-radius:14px;overflow:hidden;border:1px solid var(--ln);background:#060c1f}
.view canvas{display:block}.lvwrap{position:absolute;inset:0;z-index:2;display:none;background:radial-gradient(800px 500px at 50% 40%,#0c1d4a,#050b1f)}
.lvwrap canvas{width:100%;height:100%}
.scopeCtl{position:absolute;z-index:3;bottom:10px;right:10px;left:10px;display:none;gap:10px;flex-wrap:wrap;align-items:center;background:rgba(5,11,31,.8);border:1px solid var(--ln);border-radius:10px;padding:6px 10px;font-size:12.5px}
.hint{position:absolute;bottom:8px;left:10px;font-size:11px;color:var(--mu);background:rgba(5,11,31,.6);padding:3px 8px;border-radius:8px;pointer-events:none;z-index:1}
.no3d{display:grid;place-items:center;height:100%;color:#fcd34d;padding:20px;text-align:center}
.toast{position:absolute;top:12px;left:50%;transform:translateX(-50%) translateY(-20px);opacity:0;transition:all .3s;z-index:5;background:rgba(15,30,70,.95);border:1px solid var(--tq);border-radius:10px;padding:8px 14px;max-width:80%;font-size:13px;pointer-events:none}
.toast.show{opacity:1;transform:translateX(-50%)}
.sum{position:absolute;inset:0;z-index:6;display:none;place-items:center;background:rgba(3,8,22,.72);backdrop-filter:blur(5px)}
.sum.show{display:grid}.sum>*{max-width:92%}.sum h3{text-align:center;color:var(--tq);font-size:20px}
.kp{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;background:rgba(16,40,90,.9);border:1px solid var(--tq);border-radius:16px;padding:14px}
.kp div{background:rgba(255,255,255,.04);border-radius:10px;padding:7px}.kp span{display:block;color:var(--mu);font-size:11px}.kp b{direction:ltr;display:block;font-size:16px}
.prog{position:relative;height:8px;border-radius:8px;background:rgba(255,255,255,.06);overflow:hidden}.prog i{position:absolute;inset:0 auto 0 0;width:0;background:linear-gradient(90deg,#2ee6d6,#3b82f6,#e8c26a);box-shadow:0 0 12px rgba(46,230,214,.7)}
.prog span{position:absolute;left:6px;top:-3px;font-size:10px;display:none}
.flowbox{display:none;font-size:12.5px;background:rgba(59,130,246,.1);border:1px solid rgba(96,165,250,.35);border-radius:10px;padding:6px 9px;direction:rtl}
.warn{color:#fcd34d}.mut{color:var(--mu);font-size:12px}.need{margin-top:8px;font-size:12px;color:#fcd34d}
.right label{display:block;font-size:12.5px;margin:8px 0 4px}.right input[type=range]{width:100%;accent-color:#2ee6d6}.right select{width:100%;margin-top:4px}
.right .row{margin-top:6px}.right .row button,.right>.card>button{width:100%;margin-top:4px}
.seg{display:flex;gap:4px;margin-top:6px}.seg button{flex:1;font-size:12px}
.hud{display:grid;grid-template-columns:repeat(4,minmax(0,.7fr)) minmax(0,1.6fr) minmax(0,1.4fr);gap:8px}
.hud>div{background:var(--gl);border:1px solid var(--ln);border-radius:12px;padding:6px}
.hud h5{margin:0 0 2px;font-size:11.5px;color:var(--mu);font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.g canvas{width:100%;height:auto;display:block}.ch canvas{width:100%;height:130px;display:block}
#log{height:130px;overflow:auto;display:flex;flex-direction:column;gap:3px;font-size:11.5px}
#log .ev{padding:3px 6px;border-radius:6px;background:rgba(255,255,255,.03);border-right:2px solid #475569}
#log .ev b{color:var(--mu);font-weight:400}#log .ev.calc{border-color:var(--tq)}#log .ev.st{border-color:var(--gd)}#log .ev.ok{border-color:#4ade80}#log .ev.warn{border-color:#f87171}
.foot{display:flex;flex-wrap:wrap;justify-content:space-between;gap:8px;font-size:12px;color:#cfe3ff}
.leg i{display:inline-block;width:10px;height:10px;border-radius:3px;margin:0 6px 0 2px;vertical-align:middle}.leg .k1{background:var(--tq)}.leg .k2{background:#fcd34d}
@media (max-width:860px){.main{grid-template-columns:minmax(0,1fr)}.left{max-height:none}.center{order:-1}.hud{grid-template-columns:repeat(2,minmax(0,1fr))}.view{height:440px}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head><body>"""
