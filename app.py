import streamlit as st
import pandas as pd

# ==========================================
# 1. 页面配置与标题
# ==========================================
st.set_page_config(page_title="LNG现货套利决策模型", layout="wide")
st.title("🚢 LNG Spot Trading & Arbitrage Model")
st.markdown("---")

# ==========================================
# 2. 侧边栏：输入交易参数
# ==========================================
st.sidebar.header("📝 交易参数输入")

# A. 采购信息
st.sidebar.subheader("1. 采购端 (Purchase)")
purchase_price_usd = st.sidebar.number_input("采购价格 ($/MMBtu)", value=9.0, step=0.1)
cargo_size_tons = st.sidebar.number_input("船货规模 (吨)", value=65000, step=1000)

# B. 市场假设
st.sidebar.subheader("2. 市场端 (Market)")
current_market_price_usd = st.sidebar.number_input("当前JKM/转售价格 ($/MMBtu)", value=10.0, step=0.1)
fx_rate = st.sidebar.number_input("美元汇率 (USD/CNY)", value=7.20, step=0.01)

# C. 国内销售
st.sidebar.subheader("3. 国内端 (Domestic)")
domestic_sales_price_cny = st.sidebar.number_input("国内销售终端价 (元/方)", value=3.50, step=0.05)
regas_fee_cny = st.sidebar.number_input("接收站气化费 (元/方)", value=0.26, step=0.01)
vat_rate = st.sidebar.number_input("增值税率 (VAT)", value=0.09, step=0.01)

# ==========================================
# 3. 后台计算逻辑 (核心模型)
# ==========================================

# 单位换算常数
MMBTU_PER_TON = 52.0  # 假设值，可根据气质调整
M3_GAS_PER_TON = 1400.0 # 气化率

# 计算总体积
total_mmbtu = cargo_size_tons * MMBTU_PER_TON
total_m3 = cargo_size_tons * M3_GAS_PER_TON

# --- 策略 A: 国际转售 ---
# 假设转售操作成本 $0.05/MMBtu
resale_spread = current_market_price_usd - purchase_price_usd - 0.05
profit_resale_total_usd = resale_spread * total_mmbtu
profit_resale_total_cny = profit_resale_total_usd * fx_rate

# --- 策略 B: 进口国内 ---
# 1. 进口完税成本 (元/吨) = 采购价($/MMBtu) * 52 * 汇率 * (1+税)
import_cost_ton_cny = purchase_price_usd * MMBTU_PER_TON * fx_rate * (1 + vat_rate)
# 2. 折合单方成本 (原料)
cost_per_m3_raw = import_cost_ton_cny / M3_GAS_PER_TON
# 3. 综合入网成本 (原料+气化)
cost_per_m3_final = cost_per_m3_raw + regas_fee_cny

# 4. 单方净利
margin_per_m3 = domestic_sales_price_cny - cost_per_m3_final
# 5. 总利润
profit_import_total_cny = margin_per_m3 * total_m3

# ==========================================
# 4. 结果展示面板
# ==========================================

# 创建两列布局
col1, col2 = st.columns(2)

with col1:
    st.info("### 🌍 选项 A: 国际转售 (Resale)")
    st.metric(label="预计总利润 (RMB)", value=f"¥ {profit_resale_total_cny:,.0f}")
    st.write(f"转售差价: **${resale_spread:.2f}/MMBtu**")

with col2:
    st.success("### 🏭 选项 B: 进口销售 (Import)")
    st.metric(label="预计总利润 (RMB)", value=f"¥ {profit_import_total_cny:,.0f}")
    st.write(f"综合入网成本: **¥{cost_per_m3_final:.3f}/方**")
    st.write(f"单方净利: **¥{margin_per_m3:.3f}/方**")

st.markdown("---")

# ==========================================
# 5. 决策建议与图表
# ==========================================
st.subheader("📊 决策分析")

diff = profit_resale_total_cny - profit_import_total_cny

if diff > 0:
    st.warning(f"💡 **建议执行 [国际转售]**。比进口多赚 ¥ {diff:,.0f}")
else:
    st.success(f"💡 **建议执行 [进口国内]**。比转售多赚 ¥ {-diff:,.0f}")

# 简单的条形图对比
chart_data = pd.DataFrame({
    'Strategy': ['International Resale', 'Domestic Import'],
    'Profit (CNY)': [profit_resale_total_cny, profit_import_total_cny]
})
st.bar_chart(chart_data, x='Strategy', y='Profit (CNY)')
