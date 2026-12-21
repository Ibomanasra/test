"""التجربة الحية: تشغيل مرئي متحرك لمراحل التصنيع الست مرتبط بالقيم المحسوبة."""
from __future__ import annotations

import streamlit as st

from ui import common
from visualization.live_experiment import build_script, live_html

KEY_PARAMS = {"viscose": ["cellulose_conc", "dope_temp", "flow_rate", "hole_diameter", "bath_temp", "takeup_speed", "draw_ratio"],
              "cupro": ["cellulose_conc", "dope_temp", "flow_rate", "hole_diameter", "bath_temp", "takeup_speed", "oxygen_exposure"]}


def render() -> None:
    common.hero("🚀 التجربة الحية", "شاهد التجربة تتقدم مرحلة بمرحلة: المؤشرات والمنحنيات تتبع القيم المحسوبة من النماذج", logo=True)
    c1, c2, c3 = st.columns([1, 1, 2])
    common.choice_widget("process", "lv", c1)
    common.choice_widget("raw_material", "lv", c2)
    with c3.popover("⚙️ المتغيرات الأساسية", width="stretch"):
        for k in KEY_PARAMS[st.session_state.params["process"]]:
            common.param_widget(k, "lv")
        st.caption("كل المتغيرات متاحة في «لوحة التجارب التفاعلية».")
    res, errs = common.simulate()
    if errs:
        common.show_errors(errs)
        return
    st.session_state.last_result = res
    common.html(live_html(build_script(res)), 980)
    st.caption("المشاهد رسوم توضيحية؛ القيم في المؤشرات والمنحنيات والسجل محسوبة من نماذج MEME "
               "(حركية التفاعلات، الريولوجيا، الجريان عبر الفوهة، ملف تكوين الليف). الزمن الحقيقي مضغوط للعرض.")
    common.show_warnings(res)
