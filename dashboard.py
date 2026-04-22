"""
dashboard.py — BrewBack 用户召回看板

启动方式：
  1. 先启动后端：uvicorn app.main:app --reload
  2. 再启动看板：streamlit run dashboard.py
"""

import requests
import streamlit as st
import pandas as pd
import plotly.graph_objects as go

# ── 页面基础配置 ──────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="BrewBack · 用户召回看板",
    page_icon="🍺",
    layout="wide",
)

# 深色背景 + 暖琥珀色主色调
st.markdown("""
<style>
/* 全局背景 */
[data-testid="stAppViewContainer"] {
    background-color: #1a1410;
    color: #e8d5b0;
}
[data-testid="stSidebar"] {
    background-color: #120f0c;
}
/* 顶部工具栏 */
[data-testid="stHeader"] {
    background-color: #1a1410;
}
/* 指标卡片 */
.metric-card {
    background: linear-gradient(135deg, #2d2016 0%, #3a2a18 100%);
    border: 1px solid #c8821a;
    border-radius: 12px;
    padding: 24px 20px;
    text-align: center;
    box-shadow: 0 4px 16px rgba(200,130,26,0.15);
}
.metric-value {
    font-size: 2.6rem;
    font-weight: 800;
    color: #f0a830;
    line-height: 1.1;
}
.metric-label {
    font-size: 0.85rem;
    color: #b09060;
    margin-top: 6px;
    letter-spacing: 0.05em;
    text-transform: uppercase;
}
/* 触达文案卡片 */
.msg-card {
    background: #231a10;
    border: 1px solid #4a3520;
    border-left: 4px solid #c8821a;
    border-radius: 10px;
    padding: 18px 20px;
    margin-bottom: 14px;
}
.msg-card-header {
    display: flex;
    align-items: center;
    gap: 10px;
    margin-bottom: 10px;
}
.msg-name {
    font-size: 1.05rem;
    font-weight: 700;
    color: #f0a830;
}
.msg-tag {
    font-size: 0.75rem;
    background: #3a2810;
    border: 1px solid #7a5228;
    color: #d4a060;
    border-radius: 20px;
    padding: 2px 10px;
}
.msg-strategy {
    font-size: 0.75rem;
    background: #1e2a1a;
    border: 1px solid #4a7040;
    color: #80b870;
    border-radius: 20px;
    padding: 2px 10px;
}
.msg-text {
    color: #d4c4a0;
    font-size: 0.95rem;
    line-height: 1.65;
    margin-top: 8px;
}
.msg-reasoning {
    color: #907860;
    font-size: 0.82rem;
    font-style: italic;
    margin-top: 8px;
    line-height: 1.5;
}
/* 区块标题 */
.section-title {
    font-size: 1.2rem;
    font-weight: 700;
    color: #f0a830;
    border-bottom: 2px solid #c8821a44;
    padding-bottom: 8px;
    margin-bottom: 20px;
}
/* 全局文字颜色覆盖 */
h1, h2, h3, p, span, div { color: #e8d5b0; }
/* Plotly 背景适配 */
.js-plotly-plot { border-radius: 10px; overflow: hidden; }
/* expander 样式 */
[data-testid="stExpander"] {
    background: #2a1e12;
    border: 1px solid #4a3520;
    border-radius: 8px;
}
/* 分割线 */
hr { border-color: #4a3520; }
</style>
""", unsafe_allow_html=True)

API_BASE = "http://localhost:8000"

# 策略中文名映射
STRATEGY_NAMES = {
    "frequency_reward":    "频次奖励",
    "new_arrival_alert":   "新品预警",
    "discovery_offer":     "探索优惠",
    "exclusive_experience":"尊享体验",
}

# 策略颜色
STRATEGY_COLORS = {
    "frequency_reward":    "#f0a830",
    "new_arrival_alert":   "#e06820",
    "discovery_offer":     "#a0c840",
    "exclusive_experience":"#d060a0",
}

# ── 数据获取（带错误提示）────────────────────────────────────────────────────

# 用 session_state 计数器做缓存 key，刷新按钮时递增即可强制重拉
if "refresh_key" not in st.session_state:
    st.session_state.refresh_key = 0


@st.cache_data(ttl=30)
def fetch_analytics(cache_key: int):
    try:
        r = requests.get(f"{API_BASE}/campaigns/analytics", timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


@st.cache_data(ttl=60)
def fetch_messages(cache_key: int, limit: int = 10):
    try:
        r = requests.get(f"{API_BASE}/campaigns/messages", params={"limit": limit}, timeout=120)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return {"error": str(e)}


# ── 页面标题 ──────────────────────────────────────────────────────────────────

st.markdown(
    "<h1 style='color:#f0a830;font-size:2rem;margin-bottom:4px;'>🍺 BrewBack · 用户召回看板</h1>",
    unsafe_allow_html=True,
)
st.markdown(
    "<p style='color:#907860;font-size:0.9rem;margin-bottom:32px;'>"
    "Hops & Echo 精酿酒吧 · AI 驱动的流失用户召回系统</p>",
    unsafe_allow_html=True,
)

# ── 区块一：整体活动概览 ──────────────────────────────────────────────────────

st.markdown("<div class='section-title'>📊 区块一 · 整体活动概览</div>", unsafe_allow_html=True)

analytics_data = fetch_analytics(st.session_state.refresh_key)

if "error" in analytics_data:
    st.error(f"无法连接后端 API：{analytics_data['error']}  \n请先运行：`uvicorn app.main:app --reload`")
elif "detail" in analytics_data:
    st.warning(f"{analytics_data['detail']}")
else:
    overall = analytics_data.get("overall", {})
    total     = overall.get("total_campaigns", 0)
    conv_rate = overall.get("conversion_rate", 0)
    coupon_rate = overall.get("coupon_redemption_rate", 0)
    return_rate = overall.get("seven_day_return_rate", 0)

    c1, c2, c3, c4 = st.columns(4)
    for col, value, label in [
        (c1, str(total),                    "总触达用户数"),
        (c2, f"{conv_rate*100:.1f}%",       "整体转化率"),
        (c3, f"{coupon_rate*100:.1f}%",     "优惠券核销率"),
        (c4, f"{return_rate*100:.1f}%",     "7 日回访率"),
    ]:
        col.markdown(
            f"<div class='metric-card'>"
            f"<div class='metric-value'>{value}</div>"
            f"<div class='metric-label'>{label}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )

st.markdown("<br>", unsafe_allow_html=True)
st.markdown("---")

# ── 区块二：分策略 ROI 对比 ───────────────────────────────────────────────────

st.markdown("<div class='section-title'>📈 区块二 · 分策略 ROI 对比</div>", unsafe_allow_html=True)

if "error" not in analytics_data and "detail" not in analytics_data:
    by_strategy = analytics_data.get("by_strategy", {})

    if by_strategy:
        strategies   = list(by_strategy.keys())
        display_names = [STRATEGY_NAMES.get(s, s) for s in strategies]
        colors        = [STRATEGY_COLORS.get(s, "#888") for s in strategies]

        conv_vals = [by_strategy[s]["conversion_rate"] * 100 for s in strategies]
        roi_vals  = [by_strategy[s]["roi"] for s in strategies]

        col_left, col_right = st.columns(2)

        # 转化率柱状图
        with col_left:
            fig_conv = go.Figure(go.Bar(
                x=display_names,
                y=conv_vals,
                marker_color=colors,
                marker_line_color="#1a1410",
                marker_line_width=2,
                text=[f"{v:.1f}%" for v in conv_vals],
                textposition="outside",
                textfont=dict(color="#e8d5b0", size=13),
            ))
            fig_conv.update_layout(
                title=dict(text="各策略转化率 (%)", font=dict(color="#f0a830", size=15)),
                paper_bgcolor="#231a10",
                plot_bgcolor="#231a10",
                font=dict(color="#e8d5b0"),
                xaxis=dict(gridcolor="#3a2810", tickfont=dict(size=11)),
                yaxis=dict(gridcolor="#3a2810", ticksuffix="%"),
                margin=dict(t=50, b=20, l=10, r=10),
                height=320,
            )
            st.plotly_chart(fig_conv, use_container_width=True)

        # ROI 柱状图
        with col_right:
            fig_roi = go.Figure(go.Bar(
                x=display_names,
                y=roi_vals,
                marker_color=colors,
                marker_line_color="#1a1410",
                marker_line_width=2,
                text=[f"${v:.2f}" for v in roi_vals],
                textposition="outside",
                textfont=dict(color="#e8d5b0", size=13),
            ))
            fig_roi.update_layout(
                title=dict(text="各策略 ROI（$）", font=dict(color="#f0a830", size=15)),
                paper_bgcolor="#231a10",
                plot_bgcolor="#231a10",
                font=dict(color="#e8d5b0"),
                xaxis=dict(gridcolor="#3a2810", tickfont=dict(size=11)),
                yaxis=dict(gridcolor="#3a2810", tickprefix="$"),
                margin=dict(t=50, b=20, l=10, r=10),
                height=320,
            )
            st.plotly_chart(fig_roi, use_container_width=True)

        # 明细表格
        rows_table = []
        for s in strategies:
            d = by_strategy[s]
            rows_table.append({
                "策略":       STRATEGY_NAMES.get(s, s),
                "发送":       d["campaigns_sent"],
                "转化":       d["converted"],
                "转化率":     f"{d['conversion_rate']*100:.1f}%",
                "营收回收":   f"${d['revenue_recovered']:.2f}",
                "优惠券成本": f"${d['coupon_cost']:.2f}",
                "ROI":        f"${d['roi']:.2f}",
            })
        df = pd.DataFrame(rows_table)
        st.dataframe(
            df,
            use_container_width=True,
            hide_index=True,
        )

st.markdown("<br>", unsafe_allow_html=True)
st.markdown("---")

# ── 区块三：Agent 触达消息预览 ───────────────────────────────────────────────

st.markdown("<div class='section-title'>💬 区块三 · Agent 触达消息预览</div>", unsafe_allow_html=True)

msg_limit = st.slider("生成条数（每条约 3-5 秒）", min_value=3, max_value=28, value=10, step=1)
with st.spinner(f"正在为 {msg_limit} 位用户生成个性化文案，请稍候……"):
    messages_data = fetch_messages(st.session_state.refresh_key, msg_limit)

if isinstance(messages_data, dict) and "error" in messages_data:
    st.error(f"消息接口错误：{messages_data['error']}")
elif isinstance(messages_data, dict) and "detail" in messages_data:
    st.info(messages_data["detail"])
else:
    st.markdown(
        f"<p style='color:#907860;font-size:0.85rem;margin-bottom:16px;'>"
        f"共 {len(messages_data)} 位流失风险用户</p>",
        unsafe_allow_html=True,
    )

    # 筛选器
    archetypes = sorted(set(m.get("archetype", "") for m in messages_data))
    selected = st.multiselect(
        "按画像筛选",
        options=archetypes,
        default=archetypes,
        label_visibility="collapsed",
    )
    filtered = [m for m in messages_data if m.get("archetype", "") in selected]

    for m in filtered:
        name     = m.get("name", "—")
        archetype = m.get("archetype", "—")
        strategy  = STRATEGY_NAMES.get(m.get("strategy_type", ""), m.get("strategy_type", "—"))
        message   = m.get("message", "")
        reasoning = m.get("reasoning", "")

        st.markdown(
            f"<div class='msg-card'>"
            f"<div class='msg-card-header'>"
            f"  <span class='msg-name'>{name}</span>"
            f"  <span class='msg-tag'>{archetype}</span>"
            f"  <span class='msg-strategy'>{strategy}</span>"
            f"</div>"
            f"<div class='msg-text'>💬 {message}</div>"
            f"</div>",
            unsafe_allow_html=True,
        )
        with st.expander("查看策略推理"):
            st.markdown(
                f"<div class='msg-reasoning'>🧠 {reasoning}</div>",
                unsafe_allow_html=True,
            )

    st.markdown("<br>", unsafe_allow_html=True)

# ── 底部刷新按钮 ──────────────────────────────────────────────────────────────

st.markdown("---")
col_btn, col_hint = st.columns([1, 5])
with col_btn:
    if st.button("🔄 刷新数据"):
        st.session_state.refresh_key += 1
        st.rerun()
with col_hint:
    st.markdown(
        "<p style='color:#605040;font-size:0.8rem;padding-top:8px;'>"
        "数据缓存 30s（概览）/ 60s（文案）· 点击刷新立即重拉</p>",
        unsafe_allow_html=True,
    )
