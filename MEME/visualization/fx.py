"""تأثيرات MEME البصرية: المقدمة السينمائية، الخلفية الحية، والأرقام المتحركة.

تُحقن في الصفحة الرئيسية من إطار مكوّن صغير (نفس الأصل)، وتحترم إعداد «تقليل الحركة»
في نظام التشغيل، ويمكن إيقافها من الشريط الجانبي. الخلفية زخرفية فقط ولا تمثل بيانات.
"""
from __future__ import annotations

import json

from ui import brand

# ------------------------------------------------------------------ المقدمة (مشتركة مع نسخة المتصفح)
INTRO_CSS = """
#meme-intro{position:fixed;inset:0;z-index:2147483000;background:radial-gradient(1100px 700px at 50% 40%,#0c1d4a 0%,#050b1f 60%,#02050f 100%);
 display:grid;place-items:center;overflow:hidden;font-family:Cairo,Tajawal,'Segoe UI',sans-serif;color:#e6f1ff;
 transition:opacity 1s ease,transform 1.1s ease,filter 1s ease}
#meme-intro.out{opacity:0;transform:scale(1.06);filter:blur(6px);pointer-events:none}
#meme-intro canvas{position:absolute;inset:0;width:100%;height:100%}
#meme-intro .stage{position:relative;text-align:center;perspective:900px}
#meme-intro .emb{width:min(190px,38vw);height:min(190px,38vw);margin:0 auto;position:relative;transform-style:preserve-3d;
 animation:mmIn 2.2s cubic-bezier(.2,.8,.2,1) both, mmFloat 6s ease-in-out 2.2s infinite}
#meme-intro .emb svg{position:absolute;inset:0;width:100%;height:100%}
#meme-intro .emb .d{opacity:.16;filter:blur(.4px)}
#meme-intro .halo{position:absolute;inset:-35%;border-radius:50%;background:radial-gradient(circle,rgba(46,230,214,.35),rgba(59,130,246,.12) 40%,transparent 70%);
 animation:mmHalo 2.6s ease .6s both}
#meme-intro .word{width:min(460px,78vw);margin:26px auto 0;position:relative;overflow:hidden;opacity:0;animation:mmWord 1.4s ease 1.2s both}
#meme-intro .word svg{width:100%;height:auto;display:block}
#meme-intro .word::after{content:"";position:absolute;inset:0;background:linear-gradient(100deg,transparent 35%,rgba(255,255,255,.75) 50%,transparent 65%);
 mix-blend-mode:overlay;transform:translateX(-120%);animation:mmSweep 1.6s ease 2.3s both}
#meme-intro .tag{margin-top:18px;font-size:clamp(15px,2.4vw,22px);color:#b9d4f5;letter-spacing:.2px;opacity:0;animation:mmTag 1.2s ease 2.6s both}
#meme-intro .tag b{color:#e8c26a;font-weight:700}
#meme-intro .line{height:1px;width:min(420px,70vw);margin:18px auto 0;background:linear-gradient(90deg,transparent,#2ee6d6,#3b82f6,#e8c26a,transparent);
 transform:scaleX(0);animation:mmLine 1.4s ease 2.2s both}
#meme-intro .skip{position:absolute;bottom:26px;left:26px;background:rgba(46,230,214,.08);color:#cdeffd;border:1px solid rgba(46,230,214,.35);
 border-radius:999px;padding:8px 18px;font:inherit;font-size:14px;cursor:pointer;transition:all .25s}
#meme-intro .skip:hover,#meme-intro .skip:focus-visible{background:rgba(46,230,214,.2);box-shadow:0 0 18px rgba(46,230,214,.45);outline:none}
#meme-intro .status{position:absolute;bottom:30px;right:0;left:0;margin:auto;width:min(360px,70vw);text-align:center;font-size:13px;color:#8aa4c8;display:none}
#meme-intro .status .bar{height:3px;border-radius:3px;background:rgba(255,255,255,.08);margin-top:8px;overflow:hidden}
#meme-intro .status .bar i{display:block;height:100%;width:3%;background:linear-gradient(90deg,#2ee6d6,#3b82f6);box-shadow:0 0 10px #2ee6d6;transition:width .5s}
@keyframes mmIn{0%{opacity:0;transform:rotateY(-75deg) rotateX(18deg) scale(.55);filter:blur(10px) brightness(2)}
 60%{opacity:1;filter:blur(0) brightness(1.4)}100%{opacity:1;transform:rotateY(0) rotateX(0) scale(1);filter:none}}
@keyframes mmFloat{0%,100%{transform:rotateY(0) rotateX(0) translateY(0)}50%{transform:rotateY(14deg) rotateX(-6deg) translateY(-6px)}}
@keyframes mmHalo{0%{opacity:0;transform:scale(.4)}40%{opacity:1}100%{opacity:.55;transform:scale(1)}}
@keyframes mmWord{from{opacity:0;transform:translateY(14px);letter-spacing:12px;filter:blur(6px)}to{opacity:1;transform:none;filter:none}}
@keyframes mmSweep{to{transform:translateX(120%)}}
@keyframes mmTag{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes mmLine{to{transform:scaleX(1)}}
@media (prefers-reduced-motion:reduce){#meme-intro *{animation-duration:.01s!important;animation-delay:0s!important}}
"""


def intro_markup(status: bool = False) -> str:
    emb = brand.emblem_svg(190, p="i")
    depth = "".join(
        f'<div class="d" style="position:absolute;inset:0;transform:translateZ(-{k * 3}px)">{brand.emblem_svg(190, p=f"i{k}")}</div>'
        for k in range(1, 6))
    word = f'<svg viewBox="-6 -10 262 80" xmlns="http://www.w3.org/2000/svg">{brand._DEFS.format(p="w")}{brand.wordmark_group("w")}</svg>'
    st = ('<div class="status"><span id="mm-msg">جارٍ تجهيز المختبر الافتراضي…</span><div class="bar"><i id="mm-bar"></i></div></div>'
          if status else "")
    return (f'<div id="meme-intro" role="dialog" aria-label="MEME"><canvas id="mm-cv"></canvas>'
            f'<div class="stage"><div class="emb"><div class="halo"></div>{depth}<div style="position:absolute;inset:0">{emb}</div></div>'
            f'<div class="word">{word}</div><div class="line"></div>'
            f'<div class="tag"><b>MEME</b> – مستقبل محاكاة علوم الألياف والبوليمرات</div></div>'
            f'<button class="skip" id="mm-skip" type="button">تخطي ⏭</button>{st}</div>')


# مشهد الجزيئات والألياف (يُستخدم في المقدمة والخلفية): خيوط منحنية متعددة الطبقات مع جسيمات مضيئة
SCENE_JS = r"""
function memeScene(cv, opts){
  opts = opts || {};
  const ctx = cv.getContext('2d'); const dpr = Math.min(2, window.devicePixelRatio || 1);
  const reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  let W=0,H=0, raf=0, last=0, alive=true;
  const N = opts.particles || 70, F = opts.fibers || 7, inten = opts.intensity || 1;
  function size(){ W = cv.clientWidth || innerWidth; H = cv.clientHeight || innerHeight; cv.width = W*dpr; cv.height = H*dpr; ctx.setTransform(dpr,0,0,dpr,0,0); }
  size(); addEventListener('resize', size);
  let seed = 7; const rnd = () => (seed = (seed*16807) % 2147483647) / 2147483647;
  const P = Array.from({length:N}, () => ({x:rnd(), y:rnd(), z:.2+rnd()*.8, vx:(rnd()-.5)*.00025, vy:(rnd()-.5)*.00018, h: rnd()<.12 ? 42 : (rnd()<.5 ? 174 : 214)}));
  const L = Array.from({length:F}, (_,i) => ({y:.12+.76*rnd(), a:.04+.08*rnd(), k:1.5+2.5*rnd(), ph:rnd()*6.28, sp:(.08+.18*rnd())*(rnd()<.5?-1:1),
     z:.25+.75*rnd(), tilt:(rnd()-.5)*.5, hue: rnd()<.5 ? 174 : 210}));
  function frame(ts){
    if(!alive) return;
    const dt = Math.min(64, ts - (last||ts)); last = ts;
    if(document.hidden){ raf = requestAnimationFrame(frame); return; }
    ctx.clearRect(0,0,W,H);
    const t = ts/1000;
    for(const f of L){ // خيوط ألياف (عمق: الأبعد أبهت وأرفع)
      const alpha = (.08 + .22*f.z) * inten, lw = .6 + 2.2*f.z;
      for(let s=0;s<3;s++){ // ثلاث شعيرات متشابكة لكل خيط
        ctx.beginPath();
        for(let i=0;i<=60;i++){ const u=i/60; const x=u*W*1.1 - W*.05;
          const y=(f.y + f.tilt*(u-.5))*H + Math.sin(u*f.k*6.28 + f.ph + t*f.sp + s*2.1)*f.a*H*(.6+.4*Math.sin(t*.3+s));
          i?ctx.lineTo(x,y):ctx.moveTo(x,y); }
        ctx.strokeStyle = `hsla(${f.hue + s*8},95%,${62+s*6}%,${alpha*(1-s*.25)})`; ctx.lineWidth = lw*(1-s*.25);
        ctx.shadowColor = `hsla(${f.hue},100%,60%,${alpha})`; ctx.shadowBlur = 8*f.z; ctx.stroke(); }
    }
    ctx.shadowBlur = 0;
    for(const p of P){ // جسيمات مضيئة مع عمق مجال
      if(!reduce){ p.x += p.vx*dt*(.5+p.z); p.y += p.vy*dt*(.5+p.z); if(p.x<-.02)p.x=1.02; if(p.x>1.02)p.x=-.02; if(p.y<-.02)p.y=1.02; if(p.y>1.02)p.y=-.02; }
      const r = .6 + 2.6*p.z, a = (.15 + .55*p.z)*inten;
      const g = ctx.createRadialGradient(p.x*W,p.y*H,0,p.x*W,p.y*H,r*3.2);
      g.addColorStop(0,`hsla(${p.h},100%,75%,${a})`); g.addColorStop(1,`hsla(${p.h},100%,60%,0)`);
      ctx.fillStyle = g; ctx.beginPath(); ctx.arc(p.x*W,p.y*H,r*3.2,0,6.283); ctx.fill();
    }
    for(let i=0;i<P.length;i+=3){ const a=P[i], b=P[(i+5)%P.length]; // روابط شبكية خافتة
      const dx=(a.x-b.x)*W, dy=(a.y-b.y)*H, d=Math.hypot(dx,dy); if(d<160){ ctx.strokeStyle=`rgba(125,211,252,${(1-d/160)*.12*inten})`; ctx.lineWidth=.6;
        ctx.beginPath(); ctx.moveTo(a.x*W,a.y*H); ctx.lineTo(b.x*W,b.y*H); ctx.stroke(); } }
    if(reduce){ alive=false; return; }
    raf = requestAnimationFrame(frame);
  }
  raf = requestAnimationFrame(frame);
  return { stop(){ alive=false; cancelAnimationFrame(raf); } };
}
"""

INTRO_JS = r"""
function memeIntro(doc, opts){
  opts = opts || {};
  const el = doc.getElementById('meme-intro'); if(!el) return null;
  const sc = memeScene(doc.getElementById('mm-cv'), {particles: 110, fibers: 9, intensity: 1.25});
  let done = false;
  function close(){ if(done) return; done = true; el.classList.add('out');
    try{ sessionStorage.setItem('memeIntro','1'); }catch(e){}
    setTimeout(()=>{ sc.stop(); el.remove(); opts.onClose && opts.onClose(); }, 1100); }
  doc.getElementById('mm-skip').onclick = close;
  doc.addEventListener('keydown', e => { if(e.key==='Escape') close(); }, {once:true});
  if(!opts.hold) setTimeout(close, opts.duration || 5600);
  return { close, isDone: () => done };
}
"""


FX_JS = r"""
function memeFX(C, introHTML, introCSS){
  const P = window, D = document;
  const reduce = P.matchMedia && P.matchMedia('(prefers-reduced-motion: reduce)').matches;
  D.body.classList.toggle('meme-still', !C.motion);
  // 1) الخلفية الحية (زخرفية فقط)
  const old = D.getElementById('meme-bg');
  if (C.motion && !reduce) {
    if (!old) { const cv = D.createElement('canvas'); cv.id = 'meme-bg'; D.body.prepend(cv);
      P.__memeBg = memeScene(cv, {particles: 60, fibers: 6, intensity: .8}); }
  } else if (old) { P.__memeBg && P.__memeBg.stop(); old.remove(); }
  // 2) الأرقام المتحركة في بطاقات المقاييس (تعديل نص العقدة نفسها دون استبدالها)
  if (!P.__memeCount) {
    P.__memeCount = true;
    const last = new WeakMap();
    const num = s => { const m = s.match(/^([^0-9\-]*)(-?[0-9][0-9,]*\.?[0-9]*)(.*)$/); return m ? [m[1], m[2], m[3]] : null; };
    function animate(node, tn) {
      const txt = tn.nodeValue, parts = num(txt), prevTxt = last.get(node); last.set(node, txt);
      if (!parts || /e[+-]?\d/i.test(txt) || !prevTxt) return;
      const pp = num(prevTxt); if (!pp) return;
      const to = parseFloat(parts[1].replace(/,/g,'')), from = parseFloat(pp[1].replace(/,/g,''));
      if (!isFinite(to) || !isFinite(from) || from === to || D.body.classList.contains('meme-still') || reduce) return;
      const dec = (parts[1].split('.')[1] || '').length, t0 = performance.now(), dur = 700;
      node.__animating = true;
      (function step(now) { const f = Math.min(1, (now - t0) / dur), e = 1 - Math.pow(1 - f, 3);
        tn.nodeValue = parts[0] + (from + (to - from) * e).toFixed(dec) + parts[2];
        if (f < 1) requestAnimationFrame(step); else { tn.nodeValue = txt; node.__animating = false; } })(t0);
    }
    const scan = () => D.querySelectorAll('[data-testid="stMetricValue"] *, [data-testid="stMetricValue"]').forEach(n => {
      if (n.__animating) return; const tn = [...n.childNodes].find(c => c.nodeType === 3 && c.nodeValue.trim()); if (!tn) return;
      if (last.get(n) !== tn.nodeValue) animate(n, tn); });
    new MutationObserver(() => requestAnimationFrame(scan)).observe(D.body, {subtree: true, childList: true, characterData: true});
    scan();
  }
  // 3) المقدمة السينمائية (مرة واحدة لكل جلسة متصفح)
  let seen = !!window.__memeIntroDone; try { seen = seen || sessionStorage.getItem('memeIntro') === '1'; } catch(e) {}
  if (C.intro && !seen && !D.getElementById('meme-intro')) {
    const st = D.createElement('style'); st.textContent = introCSS; D.head.appendChild(st);
    const w = D.createElement('div'); w.innerHTML = introHTML; D.body.appendChild(w.firstChild);
    memeIntro(D, {});
  }
}
"""


def fx_html(intro: bool, motion: bool) -> str:
    """مكوّن صغير ينقل سكربت التأثيرات إلى الصفحة الأم (نفس الأصل) ليعمل هناك."""
    payload = (SCENE_JS + INTRO_JS + FX_JS + f"\nmemeFX({json.dumps({'intro': intro, 'motion': motion})}, "
               f"{json.dumps(intro_markup())}, {json.dumps(INTRO_CSS)});")
    return ("<!doctype html><html><body style='margin:0;background:transparent'><script>"
            "(function(){try{const D=window.parent.document;const s=D.createElement('script');"
            f"s.textContent={json.dumps(payload)};D.body.appendChild(s);s.remove();}}catch(e){{}}}})();"
            "</script></body></html>")
