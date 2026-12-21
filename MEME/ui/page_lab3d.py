"""المختبر ثلاثي الأبعاد: تجربة تفاعلية كاملة مرتبطة بمحرك الحسابات."""
from __future__ import annotations

import streamlit as st

from ui import common
from visualization.lab3d import lab3d_html
from visualization.lab_data import build_lab

KEYS = ["cellulose_conc", "dope_temp", "flow_rate", "hole_diameter", "n_holes", "bath_temp", "takeup_speed", "draw_ratio"]


@st.cache_data(show_spinner=False, max_entries=32)
def _lab(items: tuple) -> dict:
    from core.simulation_engine import run_simulation
    return build_lab(run_simulation(dict(items)))


def render() -> None:
    common.hero("🧪 مختبر MEME ثلاثي الأبعاد", "أجرِ التجربة بنفسك: افتح الأوعية، أضف المواد، شغّل التحريك والمضخات والصمامات، "
                "وراقب ما يحدث عيانياً ومجهرياً وجزيئياً – كل القياسات من محرك الحسابات", logo=True)
    st.warning("⚠️ مختبر افتراضي تعليمي فقط – ليس نظام تحكم في مختبر حقيقي، ولا يقدم كميات أو وصفات أو إجراءات تشغيل للمواد الخطرة.")
    c = st.columns([1, 1, 2])
    common.choice_widget("process", "l3", c[0])
    common.choice_widget("raw_material", "l3", c[1])
    with c[2].popover("⚙️ متغيرات التجربة (إعادة حساب كاملة)", width="stretch"):
        for k in KEYS:
            common.param_widget(k, "l3")
        st.caption("تغيير هذه المتغيرات يعيد تشغيل محرك الحسابات ويبني حزمة بيانات جديدة للمختبر. "
                   "عناصر التحكم داخل المشهد تستوفي بين نقاط محسوبة مسبقاً.")
    res, errs = common.simulate()
    if errs:
        common.show_errors(errs)
        return
    st.session_state.last_result = res
    lab = _lab(tuple(sorted(res["params"].items())))
    common.html(lab3d_html(lab), 1080)
    with st.expander("ℹ️ كيف يرتبط المشهد بالحسابات؟ (الافتراضات والحدود)"):
        st.markdown("""
- **محرك الحسابات (Python)** يحسب كل القيم: حركية القلونة والتعتيق (Ekenstam) والزانثنة والنضج، اللزوجة (Huggins + التشابك + Arrhenius)،
  الجريان عبر الفوهة لسائل غير نيوتوني (Weissenberg–Rabinowitsch)، فقد المرشح (Darcy)، الضغط المطلق والمقاس، ملف التخثر على طول المسار، وخصائص الليف.
- **العارض ثلاثي الأبعاد (Three.js)** لا يحسب أي قيمة علمية: يعرض السلاسل المحسوبة، ويستوفي خطياً بين نقاط **مسح محسوبة مسبقاً**
  عند تحريك منزلقات الحرارة أو التدفق أو الضغط داخل المشهد. تغيير أكثر من عنصر في الغزل يعرض نتيجة آخر عنصر فقط (مسوحات أحادية المتغير).
- **توضيحي فقط:** أشكال المعدات، حركة الفقاعات والرغوة، تأخر التسخين على الشاشة، المستويان المجهري والجزيئي، وصور المجهر المولدة. 
  الكميات المرتبطة بها (DP، γ، نسبة التخثر، التوجه، القطر، سمك القشرة) محسوبة.
- **غير محسوب:** تجانس الألياف وتوزيع العيوب (لا يوجد نموذج للتباين)؛ يُعرض خطر العيوب نوعياً من نسبة الجسيمات الهلامية المحسوبة.
- الضغط لا يغيّر سرعة التفاعلات الكيميائية في هذا النموذج؛ دوره هيدروليكي فقط.
- يتطلب WebGL ومكتبة Three.js (r128) من cdnjs؛ بدون اتصال بالإنترنت عند التشغيل المحلي لن يظهر المشهد ثلاثي الأبعاد.
""")
    common.show_warnings(res)
