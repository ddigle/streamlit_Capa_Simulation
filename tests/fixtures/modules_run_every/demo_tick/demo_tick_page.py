# Purpose: 견본 demo_tick 화면 — 1초 run_every 프래그먼트가 틱을 세고 8번째 틱에 MO-02 를 낸다.

import streamlit as st

from capa_simulation import module_api as api

ctx = api.context(__file__)
api.page_header(ctx, "틱 화면")
TICK = ctx.key("tick")
ARMED = ctx.key("armed")
if st.session_state.get(ARMED):
    st.session_state["tick_plain"] = int(st.session_state.get("tick_plain", 0)) + 1


@st.fragment(run_every=1)
def ticker() -> None:
    n = int(st.session_state.get(TICK, 0)) + 1
    st.session_state[TICK] = n
    st.write(f"틱 {n}")
    if n == 8 and not st.session_state.get(ARMED):
        st.session_state[ARMED] = True
        st.rerun()


ticker()
