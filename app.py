import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import numpy as np

# ==========================================
# 1. 页面配置
# ==========================================
st.set_page_config(page_title="LNG 交易员高级决策系统", layout="wide", initial_sidebar_state="expanded")
st.title("🚢 LNG Advanced Trading & Portfolio System")
st.markdown("---")

# ==========================================
# 2. 全局参数设置 (侧边栏)
# ==========================================
with st.sidebar:
    st.header("⚙️ 全局市场参数")
    
    # 汇率与税费
    fx_rate = st.number_input("美元汇率 (USD/CNY)", value=7.20, step=0.01)
    vat_rate = st.number_input("增值税率 (VAT)", value=0.09, format="%.2f")
    regas_fee = st.number_input("气化费 (元/方)", value=0.26, step=0.01)
    
    # 换算常数
    st.markdown("---")
    st.caption("单位换算设置")
    mmbtu_per_ton = st.number_input("MMBtu/吨", value=52.0)
    gas_per_ton = st.number_input("气化率 (方/吨)", value=1400.0)

# ==========================================
# 3. 核心计算函数
# ==========================================
def calculate_profit(vol_tons, purch_px, mkt_px, dom_px, fx, regas, vat):
    """
    返回: (转售利润CNY, 进口利润CNY, 进口单方成本CNY)
    """
    total_mmbtu = vol_tons * mmbtu_per_ton
    total_m3 = vol_tons * gas_per_ton
    
    # 策略A: 转售
    spread = mkt_px - purch_px - 0.05 # 扣除0.05操作费
    resale_profit = spread * total_mmbtu * fx
    
    # 策略B: 进口
    import_cost_ton = purch_px * mmbtu_per_ton * fx * (1 + vat)
    cost_m3 = (import_cost_ton / gas_per_ton) + regas
    margin_m3 = dom_px - cost_m3
    import_profit = margin_m3 * total_m3
    
    return resale_profit, import_profit, cost_m3

# ==========================================
# 4. 模块一：单船详细分析 & 敏感性热力图
# ==========================================
tab1, tab2 = st.tabs(["📊 单船敏感性分析 (Sensitivity)", "📋 多船投资组合 (Portfolio)"])

with tab1:
    st.subheader("1. 单船现货模拟")
    
    col_input1, col_input2, col_input3 = st.columns(3)
    with col_input1:
        p_price = st.number_input("采购成本 ($/MMBtu)", value=9.0)
    with col_input2:
        m_price = st.number_input("当前国际市价 ($/MMBtu)", value=10.0)
    with col_input3:
        d_price = st.number_input("国内预期售价 (元/方)", value=2.80)
        
    cargo_vol = st.slider("船货规模 (吨)", 60000, 75000, 65000, step=1000)

    # 实时计算
    resale_p, import_p, import_c = calculate_profit(cargo_vol, p_price, m_price, d_price, fx_rate, regas_fee, vat_rate)
    
    # 展示结果卡片
    c1, c2, c3 = st.columns(3)
    c1.metric("方案A: 国际转售利润", f"¥ {resale_p/10000:,.1f} 万", delta=f"{m_price - p_price:.2f} $/MMBtu Spread")
    c2.metric("方案B: 进口销售利润", f"¥ {import_p/10000:,.1f} 万", delta=f"{d_price - import_c:.2f} 元/方 Spread")
    
    best_strategy = "进口国内" if import_p > resale_p else "国际转售"
    diff = abs(import_p - resale_p)
    c3.success(f"🤖 建议执行: **{best_strategy}**\n\n优势金额: ¥ {diff/10000:,.1f} 万")

    st.markdown("---")
    st.subheader("🔥 敏感性分析热力图 (决策边界)")
    st.caption("颜色越红代表进口更有利，颜色越蓝代表转售更有利。白色区域代表两者利润接近。")

    # --- 热力图生成逻辑 ---
    # 生成价格矩阵
    jkm_range = np.linspace(m_price - 3, m_price + 3, 10)  # JKM价格浮动范围
    dom_range = np.linspace(d_price - 0.5, d_price + 0.5, 10) # 国内价格浮动范围
    
    z_data = [] # 存放利润差值 (进口 - 转售)
    
    for y in dom_range: # Y轴是国内价格
        row = []
        for x in jkm_range: # X轴是国际价格
            r_prof, i_prof, _ = calculate_profit(cargo_vol, p_price, x, y, fx_rate, regas_fee, vat_rate)
            # 我们计算：进口利润 - 转售利润
            # 正数(红) = 进口好; 负数(蓝) = 转售好
            diff_val = (i_prof - r_prof) / 10000 # 换算成万元
            row.append(diff_val)
        z_data.append(row)

    # 画图
    fig = go.Figure(data=go.Heatmap(
        z=z_data,
        x=jkm_range,
        y=dom_range,
        colorscale='RdBu_r', # 红蓝反转，红色代表正值(进口)
        zmid=0, # 设置0为中间分界线
        colorbar=dict(title="进口优势 (万元)"),
        hovertemplate='国际价: $%{x:.2f}<br>国内价: ¥%{y:.2f}<br>进口比转售多赚: %{z:.1f}万<extra></extra>'
    ))
    
    fig.update_layout(
        xaxis_title="国际市场价格 (JKM $/MMBtu)",
        yaxis_title="国内销售价格 (元/方)",
        height=500
    )
    st.plotly_chart(fig, use_container_width=True)


# ==========================================
# 5. 模块二：多船管理 (Portfolio)
# ==========================================
with tab2:
    st.subheader("📋 年度采购计划管理 (Portfolio Manager)")
    st.info("👇 在下方表格直接修改你的采购计划，系统会自动计算总盘子盈亏。")

    # 初始化默认数据 (如果这是第一次运行)
    if 'portfolio_data' not in st.session_state:
        st.session_state.portfolio_data = pd.DataFrame([
            {"船次": "Cargo-001", "月份": "6月", "采购价($)": 9.0, "吨数": 65000, "状态": "持仓", "锁定售价($)": 0.0, "锁定内销(¥)": 0.0},
            {"船次": "Cargo-002", "月份": "8月", "采购价($)": 9.5, "吨数": 65000, "状态": "持仓", "锁定售价($)": 0.0, "锁定内销(¥)": 0.0},
            {"船次": "Cargo-003", "月份": "11月", "采购价($)": 11.0, "吨数": 70000, "状态": "持仓", "锁定售价($)": 0.0, "锁定内销(¥)": 0.0},
        ])

    # 可编辑表格
    edited_df = st.data_editor(
        st.session_state.portfolio_data, 
        num_rows="dynamic",
        column_config={
            "状态": st.column_config.SelectboxColumn(options=["持仓", "已转售", "已进口"]),
            "采购价($)": st.column_config.NumberColumn(format="$%.2f"),
            "锁定售价($)": st.column_config.NumberColumn(help="如果是已转售，填入实际卖出价", format="$%.2f"),
            "锁定内销(¥)": st.column_config.NumberColumn(help="如果是已进口，填入实际内销价", format="¥%.2f"),
        }
    )

    # --- 组合计算逻辑 ---
    total_resale_p = 0
    total_import_p = 0
    
    st.write("---")
    st.subheader("📈 组合预估结果")
    
    # 遍历表格每一行进行计算
    for index, row in edited_df.iterrows():
        # 如果是“持仓”，用页面左侧的市场假设来估值
        # 如果是“已锁定”，用表格里锁定的价格来计算
        
        c_vol = row["吨数"]
        c_buy = row["采购价($)"]
        
        # 逻辑判断
        if row["状态"] == "持仓":
            # 模拟当前最优选择
            r_p, i_p, _ = calculate_profit(c_vol, c_buy, m_price, d_price, fx_rate, regas_fee, vat_rate)
            best_p = max(r_p, i_p)
            st.caption(f"{row['船次']}: 预计最优利润 ¥{best_p/10000:,.1f}万 (基于当前市价)")
            if r_p > i_p: total_resale_p += r_p
            else: total_import_p += i_p
            
        elif row["状态"] == "已转售":
            real_sell_usd = row["锁定售价($)"]
            # 计算实际转售利润
            spread = real_sell_usd - c_buy - 0.05
            p = spread * (c_vol * mmbtu_per_ton) * fx_rate
            total_resale_p += p
            
        elif row["状态"] == "已进口":
            real_sell_cny = row["锁定内销(¥)"]
            # 计算实际进口利润
            imp_cost = c_buy * mmbtu_per_ton * fx_rate * (1+vat_rate)
            cost_m3 = (imp_cost / gas_per_ton) + regas_fee
            p = (real_sell_cny - cost_m3) * (c_vol * gas_per_ton)
            total_import_p += p

    # 汇总展示
    grand_total = total_resale_p + total_import_p
    
    col_sum1, col_sum2 = st.columns(2)
    col_sum1.metric("📦 投资组合总预期利润", f"¥ {grand_total/10000:,.0f} 万元")
    
    # 简单的饼图展示利润来源
    if grand_total > 0:
        pie_data = pd.DataFrame({
            "Source": ["国际转售贡献", "进口国内贡献"],
            "Value": [total_resale_p, total_import_p]
        })
        st.bar_chart(pie_data, x="Source", y="Value")
