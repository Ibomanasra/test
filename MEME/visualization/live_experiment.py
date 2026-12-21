"""التجربة الحية: تشغيل مرئي لمراحل التصنيع الست مرتبط بقيم المحاكاة الفعلية.

كل مؤشر ومنحنى يتبع سلسلة قيم محسوبة من نماذج MEME (حركية التفاعلات، الريولوجيا، الجريان،
ملف تكوين الليف). الزمن الحقيقي مضغوط للعرض فقط، والمشاهد رسوم توضيحية وليست تصويراً حقيقياً.
لا توجد أي قيمة عشوائية في المؤشرات.
"""
from __future__ import annotations

import json

import numpy as np

from core import chemical_models as chem
from core.physical_models import zero_shear_viscosity

N = 60  # نقاط كل سلسلة


def _r(a, nd=4):
    return [round(float(x), nd) for x in np.asarray(a, dtype=float)]


def _const(v):
    return [None if v is None else round(float(v), 4)] * N


def _resample(x, y, n=N):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    if len(x) < 2 or x[-1] == x[0]:
        return np.full(n, y[-1] if len(y) else 0.0)
    xi = np.linspace(x[0], x[-1], n)
    return np.interp(xi, x, y)


def _ramp(target, start=0.0, k=5.0):
    u = np.linspace(0, 1, N)
    f = (1 - np.exp(-k * u)) / (1 - np.exp(-k))
    return start + (target - start) * f


def _gx(label, unit, lo, hi, series):
    return {"label": label, "unit": unit, "min": lo, "max": hi, "s": _r(series)}


def build_script(res: dict) -> dict:
    p, proc = res["params"], res["process"]
    ch, sol, fl, fb = res["chemistry"], res["solution"], res["flow"], res["fiber"]
    prof = res["profiles"]["formation"]
    raw = chem.RAW_MATERIALS[p["raw_material"]]
    atm = 1.01325
    p_before = fl["p_before_abs"] / 1e5
    p_after = fl["p_after_abs"] / 1e5
    eta0 = sol["eta0"]
    P_MAX = max(5.0, float(np.ceil(p_before * 1.25)))
    ETA_MAX = float(10 ** np.ceil(np.log10(max(eta0 * 1.4, 1.0))))
    stages = []

    # ---------------------------------------------------------------- المرحلتان 1–3 (كيميائية، مختلفة لكل طريقة)
    if proc == "viscose":
        alk = chem.alkalization(p["naoh_conc"], p["steep_temp"])
        t1 = np.linspace(0, 1.0, N)
        conv = alk["conversion"] * (1 - np.exp(-t1 / 0.2))
        stages.append({
            "key": "prep", "scene": "steep", "title": "تحضير السليلوز والقلونة", "sub": "Alkalization / Steeping",
            "real": "≈ 1 ساعة", "hours": t1.tolist()[-1],
            "T": _const(p["steep_temp"]), "P": _const(atm), "V": _const(None),
            "X": _gx("التحويل إلى سليلوز قلوي", "%", 0, 100, conv * 100),
            "chart": {"label": "نسبة التحويل (%) مع الزمن", "x": _r(t1, 3), "xl": "ساعة", "y": _r(conv * 100, 2)},
            "eq": ["Cell–OH + NaOH ⇌ Cell–O⁻Na⁺·H₂O"],
            "events": [[0.02, f"غمر لب السليلوز ({raw['label'] if 'label' in raw else p['raw_material']}) في NaOH {p['naoh_conc']:.0f}% عند {p['steep_temp']:.0f}°C"],
                       [0.5, f"انتفاخ الألياف (نسبي): ×{alk['swelling']:.2f}"],
                       [0.98, f"اكتمال القلونة: التحويل {alk['conversion'] * 100:.0f}%"]],
            "info": {"dp": raw["dp0"], "conv": float(alk["conversion"]), "swell": float(alk["swelling"])},
        })
        # التعتيق ثم الزانثاتة
        n1 = N // 2
        ta = np.linspace(0, p["aging_time"], n1)
        dp_a = chem.ekenstam_dp(raw["dp0"], chem.aging_rate(p["aging_temp"], alk["conversion"]), ta)
        tx = np.linspace(0, p["xanthation_time"], N - n1)
        gam = np.asarray(chem.xanthation(p["cs2_charge"], tx, p["xanthation_temp"])["gamma"], float)
        T2 = np.r_[np.full(n1, p["aging_temp"]), np.full(N - n1, p["xanthation_temp"])]
        G2 = np.r_[np.zeros(n1), gam]
        DP2 = np.r_[dp_a, np.full(N - n1, dp_a[-1])]
        hours = np.r_[ta, p["aging_time"] + tx]
        stages.append({
            "key": "chem", "scene": "xanth", "title": "المعالجة الكيميائية: التعتيق والزانثاتة", "sub": "Ageing + Xanthation (CS₂)",
            "real": f"≈ {p['aging_time'] + p['xanthation_time']:.1f} ساعة",
            "T": _r(T2), "P": _const(atm), "V": _const(None),
            "X": _gx("قيمة γ (زانثات/100 AGU)", "γ", 0, 60, G2),
            "chart": {"label": "درجة البلمرة DP (التعتيق) مع الزمن", "x": _r(hours, 3), "xl": "ساعة", "y": _r(DP2, 1)},
            "eq": ["Cell–O⁻Na⁺ + CS₂ → Cell–O–C(=S)–S⁻Na⁺", "3 CS₂ + 6 NaOH → 2 Na₂CS₃ + Na₂CO₃ + 3 H₂O (تفاعل جانبي)"],
            "events": [[0.02, f"التعتيق عند {p['aging_temp']:.0f}°C: تكسير تأكسدي للسلاسل (DP {raw['dp0']:.0f} ←)"],
                       [0.49, f"انتهى التعتيق: DP ≈ {dp_a[-1]:.0f}"],
                       [0.52, f"بدء الزانثاتة: CS₂ {p['cs2_charge']:.0f}% عند {p['xanthation_temp']:.0f}°C (لون برتقالي)"],
                       [0.98, f"γ بعد الزانثاتة ≈ {gam[-1]:.1f}"]],
            "info": {"dp": DP2.tolist()[-1], "gmax": float(ch["gamma_max"]), "half": n1 / N},
        })
        tr = np.linspace(0, p["ripening_time"], N)
        rip = chem.ripening(float(gam[-1]), tr, p["ripening_temp"])
        vf = np.asarray(rip["visc_factor"], float)
        eta_t = eta0 * vf / vf[-1]
        solub = np.array([chem.dissolution_viscose(float(g))["solubility"] for g in rip["gamma"]])
        stages.append({
            "key": "dope", "scene": "dissolve", "title": "تحضير محلول الغزل: الإذابة والنضج", "sub": "Dissolution + Ripening",
            "real": f"≈ {p['ripening_time']:.0f} ساعة نضج",
            "T": _const(p["ripening_temp"]), "P": _const(atm), "V": _r(eta_t),
            "X": _gx("نسبة الذوبان", "%", 0, 100, solub * 100),
            "chart": {"label": "قيمة γ أثناء النضج", "x": _r(tr, 2), "xl": "ساعة", "y": _r(rip["gamma"], 2)},
            "eq": ["النضج: انخفاض تدريجي لقيمة γ (نموذج حركي من الدرجة الأولى)", "η₀ ∝ تركيز السليلوز و DP (Huggins + التشابك)"],
            "events": [[0.02, f"إذابة الزانثات في NaOH مخفف – تركيز السليلوز {p['cellulose_conc']:.1f}%"],
                       [0.5, f"النضج عند {p['ripening_temp']:.0f}°C: γ ← {float(rip['gamma'][N // 2]):.1f}"],
                       [0.98, f"محلول جاهز: η₀ = {eta0:.3g} Pa·s، γ = {float(rip['gamma'][-1]):.1f}، جسيمات هلامية {ch['gel_particles'] * 100:.2f}%"]],
            "info": {"gel": float(ch["gel_particles"]), "eta": eta0, "ripe": float(ch["ripeness"])},
        })
    else:
        stages.append({
            "key": "prep", "scene": "linters", "title": "تحضير السليلوز (زغب القطن)", "sub": "Cotton linters / high-α pulp",
            "real": "تحضير المادة الخام",
            "T": _const(None), "P": _const(atm), "V": _const(None),
            "X": _gx("درجة البلمرة الابتدائية DP₀", "DP", 0, 2000, _ramp(raw["dp0"])),
            "chart": {"label": "نقاوة ألفا-سليلوز (%) – قيمة مرجعية للمادة", "x": _r(np.linspace(0, 1, N), 3), "xl": "—",
                      "y": _r(_ramp(ch["alpha_cellulose"] * 100), 2)},
            "eq": ["لا توجد زانثاتة ولا CS₂ في طريقة الكوبرو"],
            "events": [[0.02, f"المادة الخام: {p['raw_material']} – DP₀ ≈ {raw['dp0']:.0f}"],
                       [0.9, f"ألفا-سليلوز ≈ {ch['alpha_cellulose'] * 100:.1f}%"]],
            "info": {"dp": raw["dp0"]},
        })
        ratio = np.linspace(0.0, p["cu_ratio"], N)
        sol_c = np.array([chem.dissolution_cupro(float(x), p["dissolution_temp"])["solubility"] for x in ratio])
        stages.append({
            "key": "chem", "scene": "schweizer", "title": "كاشف شفايتزر وإذابة السليلوز", "sub": "Schweizer's reagent [Cu(NH₃)₄](OH)₂",
            "real": "مسح نسبة Cu:AGU حتى القيمة المختارة",
            "T": _const(p["dissolution_temp"]), "P": _const(atm), "V": _const(None),
            "X": _gx("نسبة الإذابة", "%", 0, 100, sol_c * 100),
            "chart": {"label": "نسبة الإذابة مقابل النسبة Cu:AGU", "x": _r(ratio, 3), "xl": "Cu:AGU", "y": _r(sol_c * 100, 2)},
            "eq": ["Cu(OH)₂ + 4 NH₃ → [Cu(NH₃)₄](OH)₂", "ارتباط Cu بمجموعتي OH عند C2/C3: تمثيل تعليمي مبسط وليس معادلة موزونة"],
            "events": [[0.02, "تكوين المعقد الأميني للنحاس (أزرق داكن)"],
                       [0.5, f"إذابة السليلوز عند {p['dissolution_temp']:.0f}°C"],
                       [0.98, f"نسبة Cu:AGU = {p['cu_ratio']:.2f} ← ذوبان {sol_c[-1] * 100:.1f}%"]],
            "info": {"sol": float(sol_c[-1])},
        })
        td = np.linspace(0, p["dissolution_time"], N)
        kdeg = chem.cupro_degradation_rate(p["oxygen_exposure"], p["dissolution_temp"])
        dp_t = chem.ekenstam_dp(raw["dp0"], kdeg, td)
        eta_t = np.array([zero_shear_viscosity("cupro", p["cellulose_conc"], float(d), p["dope_temp"],
                                               p["ea_visc"] * 1000)["eta0"] for d in dp_t])
        stages.append({
            "key": "dope", "scene": "dope_blue", "title": "محلول الغزل الأزرق والحماية من الأكسجين", "sub": "Cuprammonium dope",
            "real": f"≈ {p['dissolution_time']:.1f} ساعة",
            "T": _const(p["dope_temp"]), "P": _const(atm), "V": _r(eta_t),
            "X": _gx("درجة البلمرة DP", "DP", 0, 2000, dp_t),
            "chart": {"label": "تكسّر السلاسل بالأكسجين: DP مع الزمن", "x": _r(td, 3), "xl": "ساعة", "y": _r(dp_t, 1)},
            "eq": ["الأكسجين والضوء يكسّران السلاسل في المحلول النحاسي (نموذج Ekenstam)"],
            "events": [[0.02, f"تعرض أكسجيني نسبي = {p['oxygen_exposure']:.2f}"],
                       [0.98, f"DP عند الغزل ≈ {dp_t[-1]:.0f}، η₀ = {eta_t[-1]:.3g} Pa·s"]],
            "info": {"ox": float(p["oxygen_exposure"])},
        })

    # ---------------------------------------------------------------- 4) الغزل عبر الفوهة (حالة مستقرة محسوبة)
    pr = _ramp(p_before, atm)
    v0 = _ramp(fb["v0"] * 60)
    stages.append({
        "key": "spin", "scene": "spinneret" if proc == "viscose" else "funnel",
        "title": "عملية الغزل عبر الفوهة", "sub": "Wet spinning" if proc == "viscose" else "Stretch spinning (funnel)",
        "real": "بدء التشغيل حتى الحالة المستقرة",
        "T": _const(p["dope_temp"]), "P": _r(pr), "V": _const(eta0),
        "X": _gx("سرعة الخروج v₀", "m/min", 0, max(10.0, float(np.ceil(fb["v0"] * 60 * 1.3))), v0),
        "chart": {"label": "الضغط قبل الفوهة (bar مطلق)", "x": _r(np.linspace(0, 1, N), 3), "xl": "تقدم بدء التشغيل", "y": _r(pr, 4)},
        "eq": ["Q = (π R³ / τ_w³) ∫ τ² γ̇(τ) dτ  (Weissenberg–Rabinowitsch)", "ΔP = 2 L τ_w / R"],
        "events": [[0.02, f"تشغيل مضخة القياس: {fl['Q_hole'] * 6e7:.4f} mL/min لكل ثقب × {p['n_holes']:.0f} ثقب"],
                   [0.5, f"إجهاد القص عند الجدار τ_w = {fl['tau_w'] / 1000:.1f} kPa، Re = {fl['reynolds']:.2e}"],
                   [0.98, f"حالة مستقرة: P قبل الفوهة {p_before:.3f} bar(a)، ΔP {fl['dp_capillary'] / 1e5:.3f} bar، v₀ = {fb['v0'] * 60:.1f} m/min"]],
        "info": {"pmax": P_MAX, "holes": int(p["n_holes"]), "v0": fb["v0"] * 60, "dia": p["hole_diameter"]},
    })

    # ---------------------------------------------------------------- 5–6) من ملف تكوين الليف المحسوب
    stg = np.asarray(prof["stage"]).astype(str)
    x, d_um = np.asarray(prof["x"], float), np.asarray(prof["diameter"], float) * 1e6
    coag, vel, tt = np.asarray(prof["coagulation"], float), np.asarray(prof["v"], float) * 60, np.asarray(prof["t"], float)
    reg = np.asarray(prof["regeneration"], float)
    form = np.isin(stg, ["ترقق الخيط السائل", "التخثر في الحمام"])
    idx_f = np.where(form)[0]
    idx_d = np.where(~form)[0]
    if len(idx_f) < 2:
        idx_f = np.arange(len(x) // 2)
    if len(idx_d) < 2:
        idx_d = np.arange(len(x) // 2, len(x))
    xf = x[idx_f]
    stages.append({
        "key": "form", "scene": "bath", "title": "الترسيب وتكوين الليف", "sub": "Coagulation & regeneration",
        "real": f"≈ {tt[idx_f[-1]] - tt[idx_f[0]]:.2f} ثانية في الحمام",
        "T": _const(p["bath_temp"]), "P": _const(p_after), "V": _const(None),
        "X": _gx("التخثر", "%", 0, 100, _resample(xf, coag[idx_f] * 100)),
        "chart": {"label": "قطر الخيط (µm) على طول المسار", "x": _r(_resample(xf, xf), 4), "xl": "m", "y": _r(_resample(xf, d_um[idx_f]), 2)},
        "eq": (["2 Cell–O–CS₂Na + H₂SO₄ → 2 Cell–OH + 2 CS₂ + Na₂SO₄", "تخثر بالانتشار: δ ∝ √(D·t)"] if proc == "viscose"
               else ["تخثر بطيء في ماء دافئ يسمح بشد كبير للخيط (وصف نوعي)", "تخثر بالانتشار: δ ∝ √(D·t)"]),
        "events": [[0.02, f"الخيط السائل يدخل {'الحمام الحمضي' if proc == 'viscose' else 'الماء الدافئ في قمع الغزل'} عند {p['bath_temp']:.0f}°C"],
                   [0.5, f"تكوّن القشرة: نسبة التخثر {float(_resample(xf, coag[idx_f])[N // 2]) * 100:.0f}%"],
                   [0.98, f"عند مخرج الحمام: تخثر {fb['coag_exit'] * 100:.0f}%، إعادة تكوين {fb['reg_exit'] * 100:.0f}%، نسبة سحب الخيط {fb['spin_stretch']:.2f}"]],
        "info": {"coag": _r(_resample(xf, coag[idx_f]), 3), "dia": _r(_resample(xf, d_um[idx_f]), 2),
                 "reg": _r(_resample(xf, reg[idx_f]), 3), "ss": fb["spin_stretch"]},
    })
    xd = x[idx_d]
    ten = _ramp(fb["tenacity"], 0.0, 3.0)
    stages.append({
        "key": "finish", "scene": "finish", "title": "السحب والغسل والتجفيف واللف", "sub": "Drawing, washing, drying, winding",
        "real": f"≈ {tt[idx_d[-1]] - tt[idx_d[0]]:.2f} ثانية للمسار",
        "T": _const(None), "P": _const(None), "V": _const(None),
        "X": _gx("المتانة النهائية", "cN/dtex", 0, 4, ten),
        "chart": {"label": "قطر الليف (µm) أثناء السحب والتجفيف", "x": _r(_resample(xd, xd), 4), "xl": "m", "y": _r(_resample(xd, d_um[idx_d]), 2)},
        "eq": (["إزالة الأحماض والأملاح والكبريت بالغسل" if proc == "viscose" else "حمام حمضي مخفف يزيل النحاس والأمونيا (يُسترجعان صناعياً)",
                "التوجه ⟨cos²θ⟩ = (2f + 1) / 3"]),
        "events": [[0.02, f"السحب اللدن ×{p['draw_ratio']:.2f} – سرعة اللف {p['takeup_speed']:.0f} m/min"],
                   [0.5, "الغسل ثم التجفيف"],
                   [0.98, f"ليف نهائي: {fb['dtex']:.2f} dtex، Ø {fb['diameter_um']:.1f} µm، متانة {fb['tenacity']:.2f} cN/dtex"]],
        "info": {"dr": p["draw_ratio"], "vel": _r(_resample(xd, vel[idx_d]), 2)},
    })

    score = res["stability"]["score"]
    return {
        "process": proc, "proc_label": "الفسكوز (Viscose)" if proc == "viscose" else "الكوبرو (Cupro)",
        "ranges": {"T": [0, 100], "P": [0, P_MAX], "V": [0, ETA_MAX]},
        "stages": stages,
        "final": {"tenacity": fb["tenacity"], "elongation": fb["elongation"], "dtex": fb["dtex"], "diameter": fb["diameter_um"],
                  "regain": fb["regain"], "orientation": fb["orientation"], "score": score, "label": res["stability"]["label"],
                  "eta0": eta0, "dp": fl["dp_capillary"] / 1e5},
        "dope_rgb": [217, 119, 6] if proc == "viscose" else [37, 99, 235],
    }


def live_html(script: dict, height: int = 980) -> str:
    return _TEMPLATE.replace("__DATA__", json.dumps(script, ensure_ascii=False)).replace("__H__", str(height))


_TEMPLATE = r"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<style>
:root{--tq:#2ee6d6;--bl:#3b82f6;--gd:#e8c26a;--ink:#e6f1ff;--mu:#8aa4c8;--gl:rgba(16,30,66,.55);--ln:rgba(46,230,214,.18)}
*{box-sizing:border-box;min-width:0}
body{margin:0;font-family:Cairo,Tajawal,'Segoe UI',sans-serif;color:var(--ink);background:transparent;font-size:14px}
.app{background:radial-gradient(900px 500px at 50% 0%,rgba(59,130,246,.16),transparent 70%),linear-gradient(180deg,#071230,#050b1f);
 border:1px solid var(--ln);border-radius:20px;padding:14px;box-shadow:0 20px 60px rgba(0,0,0,.45)}
.top{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin-bottom:12px}
.ttl{display:flex;align-items:center;gap:10px}
.ttl h2{margin:0;font-size:20px;font-weight:800;background:linear-gradient(90deg,#fff,#b9fff8,#93c5fd);-webkit-background-clip:text;background-clip:text;color:transparent}
.chip{border:1px solid var(--ln);border-radius:999px;padding:3px 12px;font-size:12px;color:var(--mu);background:rgba(255,255,255,.03)}
.pill{display:inline-flex;align-items:center;gap:7px;border-radius:999px;padding:4px 13px;font-weight:700;font-size:13px;border:1px solid}
.pill i{width:9px;height:9px;border-radius:50%}
.s-ready{color:#cbd5e1;border-color:rgba(148,163,184,.4)} .s-ready i{background:#94a3b8}
.s-run{color:#86efac;border-color:rgba(74,222,128,.45);background:rgba(74,222,128,.08)} .s-run i{background:#4ade80;box-shadow:0 0 10px #4ade80;animation:bl 1s infinite}
.s-pause{color:#fcd34d;border-color:rgba(251,191,36,.45)} .s-pause i{background:#fbbf24}
.s-done{color:#b9fff8;border-color:rgba(46,230,214,.5);background:rgba(46,230,214,.08)} .s-done i{background:var(--tq);box-shadow:0 0 10px var(--tq)}
@keyframes bl{50%{opacity:.3}}
.ctr{display:flex;gap:8px;flex-wrap:wrap;align-items:center}
button,select{font-family:inherit;font-size:14px;color:var(--ink);background:rgba(46,230,214,.07);border:1px solid rgba(46,230,214,.35);border-radius:12px;padding:8px 14px;cursor:pointer;transition:all .25s;min-height:40px}
button:hover:not(:disabled),select:hover{box-shadow:0 0 18px rgba(46,230,214,.35);border-color:var(--tq);background:rgba(46,230,214,.15)}
button:focus-visible,select:focus-visible{outline:2px solid var(--tq);outline-offset:2px}
button:disabled{opacity:.4;cursor:default}
#go{background:linear-gradient(135deg,#14b8a6,#2563eb);border:0;font-weight:800;padding:8px 20px;box-shadow:0 6px 22px rgba(37,99,235,.4)}
#go:hover:not(:disabled){box-shadow:0 0 28px rgba(46,230,214,.6)}
.grid{display:grid;grid-template-columns:minmax(0,.85fr) minmax(0,2.6fr) minmax(0,.85fr);gap:12px}
.col{display:flex;flex-direction:column;gap:12px}
.card{background:var(--gl);border:1px solid var(--ln);border-radius:16px;padding:10px;backdrop-filter:blur(8px);position:relative}
.card h4{margin:0 0 6px;font-size:12.5px;color:var(--mu);font-weight:600}
.gauge canvas{width:100%;height:auto;display:block;aspect-ratio:1/0.82}
.twin{padding:0;overflow:hidden;display:flex;flex-direction:column}
.twin canvas{width:100%;display:block;aspect-ratio:16/9.2}
.twin .hd{position:absolute;top:10px;right:12px;left:12px;display:flex;justify-content:space-between;gap:8px;pointer-events:none}
.twin .hd b{font-size:16px;text-shadow:0 0 14px rgba(46,230,214,.6)}
.twin .hd span{font-size:12px;color:var(--mu)}
.twin .ft{display:flex;justify-content:space-between;gap:6px;flex-wrap:wrap;padding:6px 12px 10px;font-size:12px;color:var(--mu);border-top:1px solid var(--ln)}
.note{color:#fcd34d}
.steps{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:6px;margin:12px 0 8px}
.st{text-align:center;font-size:12px;color:var(--mu);position:relative;padding-top:4px}
.st .c{width:42px;height:42px;margin:0 auto 4px;border-radius:50%;display:grid;place-items:center;border:1.5px solid rgba(148,163,184,.35);
 font-weight:800;color:#cbd5e1;background:rgba(255,255,255,.03);transition:all .4s}
.st.on .c{border-color:var(--tq);color:#fff;box-shadow:0 0 18px rgba(46,230,214,.55),inset 0 0 12px rgba(46,230,214,.25)}
.st.ok .c{border-color:#4ade80;color:#4ade80;background:rgba(74,222,128,.08)}
.st.on{color:#fff}
.prog{height:8px;border-radius:8px;background:rgba(255,255,255,.06);overflow:hidden;position:relative}
.prog i{position:absolute;inset:0 auto 0 0;width:0;background:linear-gradient(90deg,#2ee6d6,#3b82f6,#e8c26a);box-shadow:0 0 14px rgba(46,230,214,.7)}
.prog i::after{content:"";position:absolute;inset:0;background:linear-gradient(90deg,transparent,rgba(255,255,255,.45),transparent);animation:sh 1.4s linear infinite}
@keyframes sh{from{transform:translateX(-100%)}to{transform:translateX(100%)}}
.bottom{display:grid;grid-template-columns:minmax(0,1.4fr) minmax(0,1fr);gap:12px;margin-top:12px}
#chart{width:100%;height:190px;display:block}
.log{height:190px;overflow:auto;font-size:12.5px;display:flex;flex-direction:column;gap:5px}
.log div{padding:5px 8px;border-radius:8px;background:rgba(255,255,255,.03);border-right:2px solid var(--tq);animation:fi .5s ease}
.log div b{color:var(--gd);font-weight:600;margin-left:6px}
@keyframes fi{from{opacity:0;transform:translateX(-8px)}to{opacity:1;transform:none}}
.eq{font-size:13px;direction:ltr;text-align:left;color:#b9fff8;margin-top:6px;line-height:1.8}
.eq div{direction:rtl;text-align:right}
.ov{position:absolute;inset:0;display:none;place-items:center;background:rgba(3,8,22,.72);backdrop-filter:blur(6px);border-radius:20px;z-index:5}
.ov.show{display:grid;animation:fi .6s ease}
.done{width:min(560px,92%);text-align:center;background:linear-gradient(160deg,rgba(16,40,90,.9),rgba(6,14,38,.95));border:1px solid rgba(46,230,214,.45);
 border-radius:22px;padding:22px;box-shadow:0 0 60px rgba(46,230,214,.25)}
.done svg{width:74px;height:74px}
.done svg circle{stroke-dasharray:240;stroke-dashoffset:240;animation:dr 1s ease forwards}
.done svg path{stroke-dasharray:60;stroke-dashoffset:60;animation:dr .6s ease .8s forwards}
@keyframes dr{to{stroke-dashoffset:0}}
.kp{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin:14px 0}
.kp div{background:rgba(255,255,255,.04);border:1px solid var(--ln);border-radius:12px;padding:8px}
.kp span{display:block;font-size:11.5px;color:var(--mu)} .kp b{font-size:18px;direction:ltr;display:block}
.wrap{position:relative}
@media (max-width:820px){.grid{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.grid .twin{grid-column:1/-1;order:-1}.bottom{grid-template-columns:minmax(0,1fr)}
 .steps{grid-template-columns:repeat(3,minmax(0,1fr))}.kp{grid-template-columns:repeat(2,minmax(0,1fr))}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style></head><body>
<div class="wrap"><div class="app">
 <div class="top">
  <div class="ttl"><h2>التجربة الحية</h2><span class="chip" id="proc"></span><span class="pill s-ready" id="pill"><i></i><span id="pst">جاهزة</span></span></div>
  <div class="ctr">
   <button id="go">▶ بدء المحاكاة</button><button id="pause" disabled>⏸ إيقاف مؤقت</button><button id="reset">↺ إعادة</button>
   <select id="spd" aria-label="سرعة العرض"><option value="0.5">0.5×</option><option value="1" selected>1×</option><option value="2">2×</option><option value="4">4×</option></select>
  </div>
 </div>
 <div class="grid">
  <div class="col"><div class="card gauge"><h4>درجة الحرارة</h4><canvas id="gT" width="300" height="246"></canvas></div>
   <div class="card gauge"><h4>الضغط (مطلق)</h4><canvas id="gP" width="300" height="246"></canvas></div></div>
  <div class="card twin"><canvas id="scene" width="1000" height="575"></canvas>
   <div class="hd"><b id="stTitle">اضغط «بدء المحاكاة»</b><span id="stSub"></span></div>
   <div class="ft"><span id="real">الزمن الحقيقي المقابل: —</span><span class="note">تمثيل مرئي: القيم محسوبة من النماذج، والزمن مضغوط للعرض</span></div></div>
  <div class="col"><div class="card gauge"><h4>اللزوجة η₀</h4><canvas id="gV" width="300" height="246"></canvas></div>
   <div class="card gauge"><h4 id="gXl">مؤشر المرحلة</h4><canvas id="gX" width="300" height="246"></canvas></div></div>
 </div>
 <div class="steps" id="steps"></div>
 <div class="prog"><i id="bar"></i></div>
 <div class="bottom">
  <div class="card"><h4 id="chL">المنحنى المباشر</h4><canvas id="chart" width="700" height="190"></canvas></div>
  <div class="card"><h4>سجل الأحداث والمعادلات</h4><div class="log" id="log"></div><div class="eq" id="eq"></div></div>
 </div>
</div>
<div class="ov" id="ov"><div class="done">
 <svg viewBox="0 0 80 80"><circle cx="40" cy="40" r="36" fill="none" stroke="#2ee6d6" stroke-width="4"/><path d="M24 41 L35 52 L57 29" fill="none" stroke="#2ee6d6" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>
 <h3 style="margin:8px 0 0;font-size:20px">اكتملت التجربة بنجاح</h3>
 <div style="color:#8aa4c8;font-size:13px">نتائج حسابية من نماذج MEME – ليست قياسات مخبرية</div>
 <div class="kp" id="kp"></div>
 <button id="again">↺ تشغيل مرة أخرى</button> <button id="close">عرض اللوحة</button>
</div></div></div>
<script>
{
const D = __DATA__;
const S = D.stages, NS = S.length, NPT = 60;
const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
const $ = id => document.getElementById(id);
$('proc').textContent = D.proc_label;
const ICON = ['١','٢','٣','٤','٥','٦'];
$('steps').innerHTML = S.map((s,i)=>`<div class="st" id="s${i}"><div class="c">${ICON[i]}</div>${s.title.split(':')[0]}</div>`).join('');
let state = 'ready', si = 0, u = 0, speed = 1, last = 0, t = 0, logged = {};
const STAGE_SEC = 7.5;
const lerpS = (arr, uu) => { if(!arr) return null; const f = uu*(arr.length-1), i = Math.floor(f), j = Math.min(arr.length-1, i+1); const a = arr[i], b = arr[j];
  if (a === null || b === null || a === undefined) return null; return a + (b-a)*(f-i); };
// ------------------------------------------------ مؤشرات بأسلوب لوحة القيادة الرقمية
function Gauge(cv, conf){ this.cv=cv; this.ctx=cv.getContext('2d'); this.c=conf; this.v=conf.min; this.tg=null; }
Gauge.prototype.draw = function(){
  const c=this.ctx, W=this.cv.width, H=this.cv.height, cx=W/2, cy=H*0.56, R=Math.min(W,H*1.2)*0.40, a0=Math.PI*0.75, sw=Math.PI*1.5;
  c.clearRect(0,0,W,H);
  const g=this.c, rng=g.max-g.min||1, f=Math.max(0,Math.min(1,(this.v-g.min)/rng)), idle=this.tg===null;
  // الحلقة الخلفية
  c.lineCap='round'; c.lineWidth=12; c.strokeStyle='rgba(255,255,255,.06)'; c.beginPath(); c.arc(cx,cy,R,a0,a0+sw); c.stroke();
  // التدريج
  for(let k=0;k<=40;k++){ const a=a0+sw*k/40, big=k%10===0, r1=R-14, r2=R-(big?28:21);
    c.strokeStyle=big?'rgba(230,241,255,.7)':'rgba(230,241,255,.25)'; c.lineWidth=big?2:1; c.beginPath();
    c.moveTo(cx+r1*Math.cos(a),cy+r1*Math.sin(a)); c.lineTo(cx+r2*Math.cos(a),cy+r2*Math.sin(a)); c.stroke();
    if(big){ c.fillStyle='rgba(138,164,200,.9)'; c.font='13px Cairo,sans-serif'; c.textAlign='center'; c.textBaseline='middle';
      const val=g.min+rng*k/40; c.fillText(Math.abs(val)>=1000?(val/1000).toFixed(1)+'k':(+val.toPrecision(3)).toString(), cx+(R-44)*Math.cos(a), cy+(R-44)*Math.sin(a)); } }
  if(!idle){ // القوس المضيء
    const gr=c.createLinearGradient(cx-R,cy,cx+R,cy); gr.addColorStop(0,'#2ee6d6'); gr.addColorStop(.6,'#3b82f6'); gr.addColorStop(1,g.hot?'#fb7185':'#a78bfa');
    c.strokeStyle=gr; c.lineWidth=12; c.shadowColor='#2ee6d6'; c.shadowBlur=18; c.beginPath(); c.arc(cx,cy,R,a0,a0+sw*f); c.stroke(); c.shadowBlur=0;
    // الإبرة
    const a=a0+sw*f; c.strokeStyle='#ff4d6d'; c.lineWidth=3.5; c.shadowColor='#ff4d6d'; c.shadowBlur=14;
    c.beginPath(); c.moveTo(cx-14*Math.cos(a),cy-14*Math.sin(a)); c.lineTo(cx+(R-8)*Math.cos(a),cy+(R-8)*Math.sin(a)); c.stroke(); c.shadowBlur=0;
  }
  c.fillStyle='#0b1736'; c.strokeStyle='rgba(46,230,214,.5)'; c.lineWidth=2; c.beginPath(); c.arc(cx,cy,10,0,7); c.fill(); c.stroke();
  // القراءة الرقمية
  c.textAlign='center'; c.textBaseline='alphabetic'; c.fillStyle=idle?'rgba(138,164,200,.6)':'#ffffff'; c.font='800 30px Cairo,sans-serif';
  c.shadowColor='rgba(46,230,214,.6)'; c.shadowBlur=idle?0:12;
  const txt = idle ? '—' : (Math.abs(this.v)>=100? this.v.toFixed(0) : Math.abs(this.v)>=10 ? this.v.toFixed(1) : this.v.toFixed(Math.abs(this.v)<1?3:2));
  c.fillText(txt, cx, cy+R*0.62); c.shadowBlur=0; c.font='13px Cairo,sans-serif'; c.fillStyle='#8aa4c8'; c.fillText(idle?'غير مستخدم في هذه المرحلة':g.unit, cx, cy+R*0.62+20);
};
Gauge.prototype.step = function(dt){ if(this.tg===null){ this.draw(); return; } const k = reduce?1:1-Math.exp(-dt*6); this.v += (this.tg-this.v)*k; this.draw(); };
const GT = new Gauge($('gT'), {min:D.ranges.T[0], max:D.ranges.T[1], unit:'°C'});
const GP = new Gauge($('gP'), {min:D.ranges.P[0], max:D.ranges.P[1], unit:'bar(a)'});
const GV = new Gauge($('gV'), {min:D.ranges.V[0], max:D.ranges.V[1], unit:'Pa·s'});
const GX = new Gauge($('gX'), {min:0, max:100, unit:''});
// ------------------------------------------------ المنحنى المباشر
function drawChart(){
  const cv=$('chart'), c=cv.getContext('2d'); const W=cv.width=cv.clientWidth*devicePixelRatio, H=cv.height=190*devicePixelRatio; c.scale(devicePixelRatio,devicePixelRatio);
  const w=W/devicePixelRatio, h=190; c.clearRect(0,0,w,h);
  const s=S[si], ch=s.chart; $('chL').textContent=ch.label;
  const ys=ch.y, xs=ch.x, ymin=Math.min(...ys), ymax=Math.max(...ys), pad=(ymax-ymin)*0.12||1, y0=ymin-pad, y1=ymax+pad;
  const L=44, Rr=w-10, T=12, B=h-26;
  c.strokeStyle='rgba(148,163,184,.15)'; c.lineWidth=1; c.font='11px Cairo'; c.fillStyle='#8aa4c8'; c.textAlign='right';
  for(let k=0;k<=4;k++){ const yy=T+(B-T)*k/4; c.beginPath(); c.moveTo(L,yy); c.lineTo(Rr,yy); c.stroke(); c.fillText((+(y1-(y1-y0)*k/4).toPrecision(3)).toString(), L-4, yy+4); }
  c.textAlign='center'; c.fillText(`${(+xs[0].toPrecision(3))} … ${(+xs[xs.length-1].toPrecision(3))} ${ch.xl}`, (L+Rr)/2, h-6);
  const n = Math.max(1, Math.round(u*(ys.length-1))+1);
  const px = i => L+(Rr-L)*i/(ys.length-1), py = v => B-(B-T)*(v-y0)/(y1-y0);
  const gr=c.createLinearGradient(0,T,0,B); gr.addColorStop(0,'rgba(46,230,214,.35)'); gr.addColorStop(1,'rgba(46,230,214,0)');
  c.beginPath(); c.moveTo(px(0),B); for(let i=0;i<n;i++) c.lineTo(px(i),py(ys[i])); c.lineTo(px(n-1),B); c.closePath(); c.fillStyle=gr; c.fill();
  c.beginPath(); for(let i=0;i<n;i++){ i?c.lineTo(px(i),py(ys[i])):c.moveTo(px(i),py(ys[i])); } c.strokeStyle='#2ee6d6'; c.lineWidth=2.4; c.shadowColor='#2ee6d6'; c.shadowBlur=10; c.stroke(); c.shadowBlur=0;
  c.fillStyle='#fff'; c.beginPath(); c.arc(px(n-1),py(ys[n-1]),4,0,7); c.fill();
}
// ------------------------------------------------ المشاهد التوضيحية (مرتبطة بقيم المرحلة)
const sc=$('scene'), X=sc.getContext('2d'), SW=1000, SH=575;
const dope=D.dope_rgb;
const rgb=(a,al=1)=>`rgba(${a[0]|0},${a[1]|0},${a[2]|0},${al})`, mix=(a,b,f)=>[a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f,a[2]+(b[2]-a[2])*f];
function txt(s,x,y,col='#cfe3ff',sz=16,al='center'){ X.fillStyle=col; X.font=`${Math.round(sz*1.55)}px Cairo,sans-serif`; X.textAlign=al; X.fillText(s,x,y); }
function glass(x,y,w,h,liq,level){ // وعاء زجاجي
  X.save(); X.beginPath(); X.roundRect(x,y,w,h,18); X.clip();
  const g=X.createLinearGradient(0,y+h*(1-level),0,y+h); g.addColorStop(0,rgb(liq,.55)); g.addColorStop(1,rgb(liq,.9)); X.fillStyle=g; X.fillRect(x,y+h*(1-level),w,h*level);
  X.fillStyle='rgba(255,255,255,.06)'; X.fillRect(x+8,y,10,h); X.restore();
  X.strokeStyle='rgba(185,255,248,.55)'; X.lineWidth=2; X.beginPath(); X.roundRect(x,y,w,h,18); X.stroke();
}
function roller(x,y,r,ang,col='#7dd3fc'){ const g=X.createRadialGradient(x-r*.3,y-r*.3,1,x,y,r); g.addColorStop(0,'#3b5b9a'); g.addColorStop(1,'#0e1a3d');
  X.fillStyle=g; X.beginPath(); X.arc(x,y,r,0,7); X.fill(); X.strokeStyle=col; X.lineWidth=2; X.stroke();
  X.beginPath(); for(let k=0;k<3;k++){ const a=ang+k*2.094; X.moveTo(x,y); X.lineTo(x+r*.85*Math.cos(a),y+r*.85*Math.sin(a)); } X.stroke(); }
function bubbles(x,y,w,h,n,col,sp){ for(let k=0;k<n;k++){ const ph=((t*sp*0.08+k*0.137)%1); const bx=x+((k*97)%100)/100*w, by=y+h-ph*h;
  X.fillStyle=col; X.globalAlpha=.6*(1-ph); X.beginPath(); X.arc(bx+Math.sin(t*.002+k)*4,by,2+(k%3),0,7); X.fill(); } X.globalAlpha=1; }
function chain(x,y,len,col,beads){ X.strokeStyle=col; X.lineWidth=2; X.beginPath(); X.moveTo(x,y); X.lineTo(x+len,y); X.stroke();
  for(let k=0;k<beads;k++){ X.fillStyle=col; X.beginPath(); X.arc(x+len*k/Math.max(1,beads-1),y,4.5,0,7); X.fill(); } }
const SCN = {
 steep(s,uu){ const conv=lerpS(s.X.s,uu)/100, sw=s.info.swell;
   glass(260,140,480,330,[200,230,255],.78); txt('حوض القلونة – NaOH '+'('+ (+lerpS(s.T,uu)).toFixed(0)+' °C)',500,120);
   for(let k=0;k<7;k++){ const x=300+k*62, dip=Math.min(1,uu*3), y=170+dip*120; const th=8+8*(sw-1)*conv;
     X.fillStyle=rgb(mix([245,245,240],[238,214,160],conv),.95); X.fillRect(x,y,th,150); X.strokeStyle='rgba(0,0,0,.25)'; X.strokeRect(x,y,th,150); }
   bubbles(270,170,460,290,26,'rgba(255,255,255,.8)',1);
   txt(`صفائح لب السليلوز تنتفخ ×${(1+(sw-1)*conv).toFixed(2)} ويتحول ${(conv*100).toFixed(0)}% إلى سليلوز قلوي`,500,515,'#b9fff8',17); },
 linters(s,uu){ glass(330,170,340,300,[180,200,255],.25); txt('زغب القطن عالي النقاوة',500,140);
   for(let k=0;k<26;k++){ const ph=(k*0.37+uu*0.8+t*0.00005)%1, x=360+((k*53)%280), y=150+ph*280;
     X.strokeStyle='rgba(245,245,255,.85)'; X.lineWidth=2; X.beginPath(); for(let i=0;i<10;i++){ const xx=x+i*4, yy=y+Math.sin(i*1.3+k)*5; i?X.lineTo(xx,yy):X.moveTo(xx,yy);} X.stroke(); }
   txt(`DP₀ ≈ ${(+lerpS(s.X.s,uu)).toFixed(0)}`,500,515,'#b9fff8',18); },
 xanth(s,uu){ const half=s.info.half, aging=uu<half, g=lerpS(s.X.s,uu), gf=Math.min(1,g/Math.max(1,s.info.gmax));
   const cx=500, cy=300, R=150; X.save(); X.translate(cx,cy); X.rotate(t*0.0012*speed);
   X.strokeStyle='rgba(185,255,248,.6)'; X.lineWidth=3; X.beginPath(); X.arc(0,0,R,0,7); X.stroke();
   for(let k=0;k<70;k++){ const a=k*2.4, r=(k*37%130); X.fillStyle=rgb(mix([240,232,210],[232,140,30],aging?0:gf),.95); X.beginPath(); X.arc(r*Math.cos(a),r*Math.sin(a)+30,6+(k%4),0,7); X.fill(); }
   X.restore(); txt(aging?'التعتيق: تكسير السلاسل بالأكسجين':'الزانثاتة: تفاعل مع CS₂ (اللون البرتقالي يزداد مع γ)',cx,110);
   const dp=s.chart.y[Math.round(uu*(s.chart.y.length-1))]; chain(330,500,340*dp/s.chart.y[0],'#93c5fd',Math.max(2,Math.round(14*dp/s.chart.y[0])));
   txt(`طول السلسلة (DP ≈ ${dp.toFixed(0)})`,500,540,'#93c5fd',15); },
 schweizer(s,uu){ const so=lerpS(s.X.s,uu)/100; glass(300,150,400,320,mix([150,190,255],[20,40,170],Math.min(1,uu*1.2)),.8);
   txt('[Cu(NH₃)₄]²⁺ – كاشف شفايتزر',500,125);
   for(let k=0;k<12;k++){ const x=340+(k%6)*60, y=230+Math.floor(k/6)*110; X.strokeStyle=`rgba(245,245,255,${.9*(1-so)})`; X.lineWidth=3; X.beginPath();
     for(let i=0;i<8;i++){ const xx=x+i*5, yy=y+Math.sin(i+k)*6; i?X.lineTo(xx,yy):X.moveTo(xx,yy);} X.stroke(); }
   for(let k=0;k<30;k++){ const a=t*0.001+k, x=500+Math.cos(a*1.3)*170*((k%7)/7), y=320+Math.sin(a)*120*((k%5)/5); X.fillStyle='rgba(96,165,250,.9)'; X.beginPath(); X.arc(x,y,3.5,0,7); X.fill(); }
   txt(`ذوبان السليلوز: ${(so*100).toFixed(1)}%`,500,515,'#b9fff8',18); },
 dissolve(s,uu){ const eta=lerpS(s.V,uu)||1, w=0.004/Math.pow(eta,0.3); glass(320,140,360,330,dope,.82); txt('خزان الإذابة والنضج – محلول الفسكوز',500,118);
   X.save(); X.translate(500,300); X.rotate(t*w*speed); X.strokeStyle='#cbd5e1'; X.lineWidth=5; X.beginPath(); X.moveTo(-120,0); X.lineTo(120,0); X.moveTo(0,-60); X.lineTo(0,60); X.stroke(); X.restore();
   X.strokeStyle='#cbd5e1'; X.lineWidth=5; X.beginPath(); X.moveTo(500,60); X.lineTo(500,300); X.stroke();
   for(let k=0;k<Math.round(4+s.info.gel*4000);k++){ X.fillStyle='rgba(255,255,255,.7)'; X.beginPath(); X.arc(340+(k*71%320),200+(k*53%240),2,0,7); X.fill(); }
   txt(`سرعة الخلاط تقل مع ارتفاع اللزوجة: η₀ = ${eta.toPrecision(3)} Pa·s`,500,515,'#b9fff8',17); },
 dope_blue(s,uu){ glass(320,140,360,330,[25,50,170],.82); txt('محلول النحاس والأمونيا (محمي من الهواء)',500,118);
   X.fillStyle='rgba(185,255,248,.25)'; X.fillRect(310,128,380,14); txt('غطاء محكم / غاز خامل',500,165,'#cbd5e1',13);
   const nO=Math.round(s.info.ox*30); for(let k=0;k<nO;k++){ const ph=((t*0.0004+k*0.21)%1); X.fillStyle='rgba(255,120,120,.75)'; X.beginPath(); X.arc(340+(k*67%320),460-ph*290,3,0,7); X.fill(); }
   const dp=lerpS(s.X.s,uu); chain(330,505,340*dp/s.X.s[0],'#93c5fd',Math.max(2,Math.round(14*dp/s.X.s[0])));
   txt(`O₂ يكسر السلاسل: DP ≈ ${dp.toFixed(0)}`,500,545,'#93c5fd',15); },
 spinneret(s,uu){ const pf=(lerpS(s.P,uu)-1)/(s.info.pmax-1), v=lerpS(s.X.s,uu);
   X.strokeStyle=rgb(dope,.9); X.lineWidth=16; X.beginPath(); X.moveTo(80,120); X.lineTo(300,120); X.lineTo(300,250); X.stroke();
   X.save(); X.translate(160,120); X.rotate(t*0.004*speed*Math.max(.1,uu)); X.fillStyle='#1e3a8a'; X.beginPath(); for(let k=0;k<10;k++){ const a=k*0.628, r=k%2?26:34; X.lineTo(r*Math.cos(a),r*Math.sin(a)); } X.fill(); X.strokeStyle='#7dd3fc'; X.stroke(); X.restore();
   txt('مضخة قياس',160,80,'#cfe3ff',14); X.fillStyle='rgba(148,163,184,.5)'; X.fillRect(270,175,60,26); txt('مرشح',300,168,'#cfe3ff',13);
   const glow=Math.min(1,Math.max(0,pf)); X.fillStyle=`rgba(${120+135*glow},${200-100*glow},${255-155*glow},.9)`; X.shadowColor='#2ee6d6'; X.shadowBlur=20*glow;
   X.beginPath(); X.roundRect(220,250,160,26,8); X.fill(); X.shadowBlur=0; txt('فوهة الغزل',300,300,'#cfe3ff',14);
   for(let j=0;j<9;j++){ const x=232+j*17; for(let k=0;k<8;k++){ const ph=((t*0.0006*speed*(.2+v/Math.max(1,s.info.v0))+k/8)%1); const y=276+ph*250*uu;
     X.fillStyle=rgb(dope,.9*(1-ph)); X.beginPath(); X.arc(x,y,2.2,0,7); X.fill(); } X.strokeStyle=rgb(dope,.5); X.lineWidth=1.5; X.beginPath(); X.moveTo(x,276); X.lineTo(x,276+250*uu); X.stroke(); }
   txt(`${s.info.holes} ثقب × ${s.info.dia.toFixed(0)} µm`,640,200,'#b9fff8',17); txt(`P = ${(+lerpS(s.P,uu)).toFixed(3)} bar(a)`,640,240,'#fff',22); txt(`v₀ = ${v.toFixed(1)} m/min`,640,280,'#fff',22); },
 funnel(s,uu){ const v=lerpS(s.X.s,uu); X.fillStyle=rgb(dope,.9); X.beginPath(); X.roundRect(420,80,160,26,8); X.fill(); txt('فوهة الغزل',500,70,'#cfe3ff',14);
   X.fillStyle='rgba(56,189,248,.18)'; X.beginPath(); X.moveTo(360,110); X.lineTo(640,110); X.lineTo(520,470); X.lineTo(480,470); X.closePath(); X.fill(); X.strokeStyle='rgba(125,211,252,.7)'; X.stroke();
   txt('قمع الغزل: ماء دافئ يشد الخيط',740,200,'#b9fff8',16);
   for(let j=0;j<7;j++){ const x0=440+j*20; X.strokeStyle=rgb(dope,.8); X.lineWidth=2.4-1.8*uu; X.beginPath(); X.moveTo(x0,106); X.quadraticCurveTo(x0+(500-x0)*.5,300,500+(j-3)*1.5,470*Math.min(1,.3+uu)); X.stroke(); }
   for(let k=0;k<40;k++){ const ph=((t*0.0005*speed+k/40)%1); const y=110+ph*360*uu; const x=500+(k%7-3)*20*(1-ph); X.fillStyle='rgba(185,255,248,.8)'; X.beginPath(); X.arc(x,y,1.8,0,7); X.fill(); }
   txt(`P = ${(+lerpS(s.P,uu)).toFixed(3)} bar(a)   v₀ = ${v.toFixed(2)} m/min`,500,525,'#fff',19); },
 bath(s,uu){ const co=s.info.coag, di=s.info.dia, n=co.length;
   const top=150, bot=470; const g=X.createLinearGradient(0,top,0,bot); g.addColorStop(0,'rgba(56,189,248,.16)'); g.addColorStop(1,'rgba(37,99,235,.38)');
   X.fillStyle=g; X.fillRect(120,top,700,bot-top); X.strokeStyle='rgba(125,211,252,.7)'; X.lineWidth=2; X.strokeRect(120,top,700,bot-top);
   txt(D.process==='viscose'?'حمام الترسيب الحمضي':'حمام الماء / الترسيب',470,bot+30,'#7dd3fc',16);
   X.fillStyle=rgb(dope,.9); X.fillRect(150,top+20,30,14); const reach=Math.max(.02,uu);
   for(let j=0;j<5;j++){ for(let i=0;i<n-1;i++){ const f=i/(n-1); if(f>reach) break; const x=165+f*620, y=top+34+j*4+Math.sin(Math.PI*Math.min(1,f*1.4)/2)*(180+j*10)-(f>.86?(f-.86)/.14*(200+j*10):0);
     const x2=165+(i+1)/(n-1)*620; X.strokeStyle=rgb(mix(dope,[230,252,255],co[i]),.95); X.lineWidth=Math.max(1,di[i]/di[0]*5); X.beginPath(); X.moveTo(x,y); X.lineTo(x2,y); X.stroke(); } }
   if(D.process==='viscose') bubbles(400,top,400,bot-top,18,'rgba(255,230,150,.8)',1.2);
   roller(800,top+40,24,t*0.004*speed); txt('بكرة السحب',800,top-6,'#cfe3ff',14);
   const i=Math.round(uu*(n-1)); txt(`تخثر ${(co[i]*100).toFixed(0)}%  ·  Ø ${di[i].toFixed(1)} µm  ·  إعادة تكوين ${(s.info.reg[i]*100).toFixed(0)}%`,470,120,'#fff',18);
   if(D.process==='viscose') txt('فقاعات: CS₂ المتحرر من إعادة التكوين',640,bot-12,'#fde68a',12); },
 finish(s,uu){ const y=250; roller(140,y,30,t*0.004*speed); roller(320,y,30,t*0.004*speed*s.info.dr); txt('السحب اللدن ×'+s.info.dr.toFixed(2),230,y-55,'#cfe3ff',15);
   X.strokeStyle='rgba(230,252,255,.9)'; X.lineWidth=2; X.beginPath(); X.moveTo(140,y-30); X.lineTo(900,y-30); X.stroke();
   X.fillStyle='rgba(56,189,248,.18)'; X.fillRect(400,y-90,150,120); X.strokeStyle='rgba(125,211,252,.7)'; X.strokeRect(400,y-90,150,120); txt('غسل',475,y-100,'#7dd3fc',15);
   for(let k=0;k<20;k++){ const ph=((t*0.001+k*0.13)%1); X.fillStyle='rgba(125,211,252,.8)'; X.beginPath(); X.arc(410+(k*29%130),y-85+ph*110,2,0,7); X.fill(); }
   X.fillStyle='rgba(251,146,60,.14)'; X.fillRect(590,y-90,150,120); X.strokeStyle='rgba(251,146,60,.7)'; X.strokeRect(590,y-90,150,120); txt('تجفيف',665,y-100,'#fdba74',15);
   for(let k=0;k<5;k++){ X.strokeStyle='rgba(253,186,116,.5)'; X.beginPath(); for(let i=0;i<20;i++){ const xx=605+k*28+Math.sin(i*.6+t*.004)*4, yy=y+20-i*5; i?X.lineTo(xx,yy):X.moveTo(xx,yy);} X.stroke(); }
   const rb=24+50*uu; const g=X.createRadialGradient(860,y-30,5,860,y-30,rb); g.addColorStop(0,'#e6f1ff'); g.addColorStop(1,'#7dd3fc'); X.fillStyle=g; X.beginPath(); X.arc(860,y-30,rb,0,7); X.fill();
   txt('بكرة اللف',860,y+70,'#cfe3ff',15);
   const F=D.final; txt(`ليف نهائي: ${F.dtex.toFixed(2)} dtex · Ø ${F.diameter.toFixed(1)} µm · ${F.tenacity.toFixed(2)} cN/dtex`,500,470,'#fff',19); }
};
function drawScene(){ X.clearRect(0,0,SW,SH); const s=S[si];
  const g=X.createRadialGradient(500,280,40,500,280,560); g.addColorStop(0,'rgba(59,130,246,.10)'); g.addColorStop(1,'rgba(0,0,0,0)'); X.fillStyle=g; X.fillRect(0,0,SW,SH);
  X.strokeStyle='rgba(46,230,214,.05)'; X.lineWidth=1; for(let x=0;x<SW;x+=40){ X.beginPath(); X.moveTo(x,0); X.lineTo(x,SH); X.stroke(); } for(let y=0;y<SH;y+=40){ X.beginPath(); X.moveTo(0,y); X.lineTo(SW,y); X.stroke(); }
  if(state==='ready'){ txt('مختبر MEME الافتراضي',500,250,'#fff',30); txt('سيتم تشغيل 6 مراحل؛ كل مؤشر يتبع القيم المحسوبة من النماذج',500,295,'#8aa4c8',17); return; }
  SCN[s.scene](s,u); }
// ------------------------------------------------ التحكم والحلقة الزمنية
function setState(sv){ state=sv; const map={ready:['s-ready','جاهزة'],run:['s-run','المحاكاة تعمل'],pause:['s-pause','متوقفة مؤقتاً'],done:['s-done','اكتملت']};
  $('pill').className='pill '+map[sv][0]; $('pst').textContent=map[sv][1];
  $('go').disabled = sv==='run'; $('go').textContent = sv==='pause' ? '▶ استئناف' : '▶ بدء المحاكاة'; $('pause').disabled = sv!=='run'; }
function addLog(text){ const d=document.createElement('div'); d.innerHTML=`<b>${S[si].title.split(':')[0]}</b>`; d.appendChild(document.createTextNode(text)); $('log').prepend(d); }
function enterStage(i){ si=i; u=0; const s=S[i]; $('stTitle').textContent=`${i+1}. ${s.title}`; $('stSub').textContent=s.sub; $('real').textContent='الزمن الحقيقي المقابل: '+s.real;
  $('gXl').textContent=s.X.label; GX.c={min:s.X.min,max:s.X.max,unit:s.X.unit}; GX.v=s.X.min;
  $('eq').innerHTML=''; s.eq.forEach(e=>{ const d=document.createElement('div'); d.textContent=e; $('eq').appendChild(d); });
  S.forEach((_,k)=>{ const el=$('s'+k); el.className='st'+(k<i?' ok':k===i?' on':''); }); }
function targets(){ const s=S[si]; const T=lerpS(s.T,u), P=lerpS(s.P,u), V=lerpS(s.V,u);
  GT.tg=T; GP.tg=P; GV.tg=V; GX.tg=lerpS(s.X.s,u);
  if(T===null) GT.v=GT.c.min; if(P===null) GP.v=GP.c.min; if(V===null) GV.v=GV.c.min;
  s.events.forEach((e,k)=>{ const key=si+'_'+k; if(u>=e[0] && !logged[key]){ logged[key]=1; addLog(e[1]); } }); }
function finish(){ setState('done'); S.forEach((_,k)=>$('s'+k).className='st ok'); const F=D.final;
  const items=[['المتانة',F.tenacity.toFixed(2)+' cN/dtex'],['الاستطالة',F.elongation.toFixed(1)+' %'],['الكثافة الطولية',F.dtex.toFixed(2)+' dtex'],
    ['القطر',F.diameter.toFixed(1)+' µm'],['استعادة الرطوبة',F.regain.toFixed(1)+' %'],['الاستقرار',F.score.toFixed(0)+' / 100 ('+F.label+')']];
  $('kp').innerHTML=''; items.forEach(([k,v])=>{ const d=document.createElement('div'); const a=document.createElement('span'); a.textContent=k; const b=document.createElement('b'); b.textContent=v; d.append(a,b); $('kp').appendChild(d); });
  $('ov').classList.add('show'); }
function loop(ts){ const dt=Math.min(0.1,(ts-(last||ts))/1000); last=ts; t=ts;
  if(state==='run'){ u += dt*speed/STAGE_SEC; if(u>=1){ u=1; targets(); if(si<NS-1){ enterStage(si+1); } else { finish(); } } targets(); }
  $('bar').style.width = (state==='ready'?0:((si+u)/NS*100))+'%';
  [GT,GP,GV,GX].forEach(g=>g.step(dt)); drawScene(); if(state!=='ready') drawChart();
  requestAnimationFrame(loop); }
function reset(){ state='ready'; si=0; u=0; logged={}; $('log').innerHTML=''; $('eq').innerHTML=''; $('ov').classList.remove('show');
  [GT,GP,GV,GX].forEach(g=>{ g.tg=null; g.v=g.c.min; }); $('stTitle').textContent='اضغط «بدء المحاكاة»'; $('stSub').textContent=''; $('real').textContent='الزمن الحقيقي المقابل: —';
  S.forEach((_,k)=>$('s'+k).className='st'); setState('ready');
  const cv=$('chart'); cv.getContext('2d').clearRect(0,0,cv.width,cv.height); }
$('go').onclick=()=>{ if(state==='ready'||state==='done'){ reset(); enterStage(0); } setState('run'); };
$('pause').onclick=()=>setState('pause');
$('reset').onclick=reset; $('again').onclick=()=>{ reset(); enterStage(0); setState('run'); }; $('close').onclick=()=>$('ov').classList.remove('show');
$('spd').onchange=e=>speed=parseFloat(e.target.value);
reset(); requestAnimationFrame(loop);
}
</script></body></html>"""
