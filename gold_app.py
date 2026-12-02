"""Run: python -m streamlit run gold_app.py   (keep your gold CSV in the same folder)"""
import glob, json, os, urllib.request
import altair as alt
import pandas as pd
import streamlit as st
from gold_common import *

st.set_page_config(page_title="Gold Price Predictor", page_icon="🪙", layout="wide")
st.markdown("""<style>
.block-container{padding-top:1.5rem;max-width:1200px}
.hero{background:linear-gradient(135deg,#1c1707,#4a3a0c);padding:1.6rem 2rem;border-radius:16px;margin-bottom:1.2rem}
.hero h1{margin:0;color:#f3d36b;font-size:2.1rem}
.hero p{margin:.4rem 0 0;color:#eee6c8;font-size:1rem}
div[data-testid="stMetric"]{background:rgba(201,162,39,.10);border:1px solid rgba(201,162,39,.40);
  padding:14px 18px;border-radius:14px}

.bigcard{background:linear-gradient(135deg,#1c1707,#4a3a0c);border-radius:18px;padding:1.6rem 2rem;margin:.6rem 0 1rem}
.bigcard .lab{color:#eee6c8;font-size:1rem}
.bigcard .num{color:#f3d36b;font-size:3.2rem;font-weight:700;line-height:1.2}
.bigcard .sub{color:#eee6c8;font-size:1rem}
</style>""", unsafe_allow_html=True)

NAMES = dict(x.split("|") for x in """USD|United States - Dollar;INR|India - Rupee;EUR|Eurozone - Euro;GBP|United Kingdom - Pound;
JPY|Japan - Yen;CNY|China - Yuan;AED|UAE - Dirham;SAR|Saudi Arabia - Riyal;KWD|Kuwait - Dinar;BHD|Bahrain - Dinar;
JOD|Jordan - Dinar;IQD|Iraq - Dinar;OMR|Oman - Rial;QAR|Qatar - Riyal;LYD|Libya - Dinar;TND|Tunisia - Dinar;
DZD|Algeria - Dinar;RSD|Serbia - Dinar;MKD|North Macedonia - Denar;SDG|Sudan - Pound;EGP|Egypt - Pound;ILS|Israel - Shekel;
TRY|Turkey - Lira;IRR|Iran - Rial;PKR|Pakistan - Rupee;BDT|Bangladesh - Taka;LKR|Sri Lanka - Rupee;NPR|Nepal - Rupee;
AFN|Afghanistan - Afghani;MVR|Maldives - Rufiyaa;BTN|Bhutan - Ngultrum;MMK|Myanmar - Kyat;THB|Thailand - Baht;
VND|Vietnam - Dong;IDR|Indonesia - Rupiah;MYR|Malaysia - Ringgit;SGD|Singapore - Dollar;PHP|Philippines - Peso;
KRW|South Korea - Won;HKD|Hong Kong - Dollar;TWD|Taiwan - Dollar;KHR|Cambodia - Riel;LAK|Laos - Kip;MNT|Mongolia - Tugrik;
KZT|Kazakhstan - Tenge;UZS|Uzbekistan - Som;AUD|Australia - Dollar;NZD|New Zealand - Dollar;CAD|Canada - Dollar;
MXN|Mexico - Peso;BRL|Brazil - Real;ARS|Argentina - Peso;CLP|Chile - Peso;COP|Colombia - Peso;PEN|Peru - Sol;
UYU|Uruguay - Peso;BOB|Bolivia - Boliviano;PYG|Paraguay - Guarani;VES|Venezuela - Bolivar;CHF|Switzerland - Franc;
SEK|Sweden - Krona;NOK|Norway - Krone;DKK|Denmark - Krone;ISK|Iceland - Krona;PLN|Poland - Zloty;CZK|Czechia - Koruna;
HUF|Hungary - Forint;RON|Romania - Leu;BGN|Bulgaria - Lev;UAH|Ukraine - Hryvnia;RUB|Russia - Ruble;BYN|Belarus - Ruble;
GEL|Georgia - Lari;AMD|Armenia - Dram;AZN|Azerbaijan - Manat;ZAR|South Africa - Rand;NGN|Nigeria - Naira;
KES|Kenya - Shilling;GHS|Ghana - Cedi;ETB|Ethiopia - Birr;TZS|Tanzania - Shilling;UGX|Uganda - Shilling;
MAD|Morocco - Dirham;XOF|West Africa - CFA Franc;XAF|Central Africa - CFA Franc;ZMW|Zambia - Kwacha;BWP|Botswana - Pula;
MUR|Mauritius - Rupee;AOA|Angola - Kwanza;SYP|Syria - Pound;LBP|Lebanon - Pound;YER|Yemen - Rial;JMD|Jamaica - Dollar;
TTD|Trinidad and Tobago - Dollar;DOP|Dominican Republic - Peso;CRC|Costa Rica - Colon;GTQ|Guatemala - Quetzal;
CUP|Cuba - Peso;HTG|Haiti - Gourde;FJD|Fiji - Dollar""".replace("\n", "").split(";"))
SYMBOLS = {"USD": "$", "INR": "₹", "EUR": "€", "GBP": "£", "JPY": "¥", "CNY": "¥"}
# used only if the live rate service cannot be reached (approximate, update by hand)
FALLBACK = {"USD": 1.0, "INR": 95.0, "KWD": 0.31, "BHD": 0.376, "JOD": 0.709, "IQD": 1310.0}


@st.cache_data(ttl=3600)
def live_rates():
    try:
        with urllib.request.urlopen("https://open.er-api.com/v6/latest/USD", timeout=6) as r:
            data = json.load(r)
        if data.get("result") == "success":
            return data["rates"], data.get("time_last_update_utc", "")
    except Exception:
        pass
    return None, ""


RATES, RATES_TIME = live_rates()
RATE_TABLE = RATES or FALLBACK

# ---------- sidebar ----------
folder = os.path.dirname(os.path.abspath(__file__))
files = sorted(glob.glob(os.path.join(folder, "*.csv")), key=os.path.getmtime, reverse=True)
yearly = [f for f in files if os.path.basename(f).lower().startswith("xauusd")]
with st.sidebar:
    st.markdown("## 🪙 Gold Predictor")
    page = st.radio("Menu", ["🏠 Dashboard", "📈 Price history", "🎯 Model accuracy", "💰 Buy rule",
                             "🔮 Forecast", "ℹ️ About"], label_visibility="collapsed")
    st.divider()
    with st.expander("📂 Data"):
        up = st.file_uploader("Gold CSV (optional)", type="csv", accept_multiple_files=True,
                              help="Leave empty to use the CSV files in the app folder.")
        pick = None
        if not up and files:
            options = (["All xauusd files (combined)"] if len(yearly) > 1 else []) + [os.path.basename(f) for f in files]
            pick = st.selectbox("CSV in app folder", options)
    with st.expander("💱 Currency"):
        codes = sorted(RATE_TABLE, key=lambda c: NAMES.get(c, c))
        code = st.selectbox("Show prices in", codes, index=codes.index("INR") if "INR" in codes else 0,
                            format_func=lambda c: f"{NAMES.get(c, c)} ({c})")
        rate = st.number_input(f"{code} per 1 US dollar", value=float(RATE_TABLE[code]), min_value=0.0001,
                               format="%.4f", key=f"rate_{code}",
                               help="Filled automatically. You can type your own rate.")
        unit = st.radio("Price per", ["troy ounce", "gram"], horizontal=True)
        if RATES:
            st.caption(f"Live rates, updated {RATES_TIME[:16]}.")
        else:
            st.warning("Could not reach the live rate service. Showing a few approximate currencies. Type today's rate yourself.")
        st.caption("One rate is applied to all dates: a display conversion, not real past local prices.")
    with st.expander("⚙️ Buy rule settings"):
        thr = st.slider("Buy only if predicted rise is above (%)", 0.0, 1.0, 0.0, 0.05)
        cost = st.slider("Trading cost per buy or sell (%)", 0.0, 0.5, 0.0, 0.01)
        st.caption("Try cost 0.15 to see the advantage disappear.")

df = None
try:
    if up:
        df = load_data(up)
    elif pick:
        df = load_data(yearly if pick.startswith("All xauusd") else os.path.join(folder, pick))
except Exception as e:
    st.error(f"Could not read the data file. {e}")
    st.stop()
if df is None:
    st.warning("Put your gold CSV in the same folder as this app, or upload it in the sidebar (📂 Data).")
    st.stop()

d = make_features(df)
model, train, test, sc = train_and_test(d)
bt = backtest(test, thr, cost)
last = d.iloc[-1]
pred = model.predict(d[FEATURES].iloc[[-1]])[0]
strat, hold = bt["Strategy"].iloc[-1], bt["BuyHold"].iloc[-1]
nxt = pd.bdate_range(last["Date"] + pd.Timedelta(days=1), periods=1)[0]

# ---------- currency conversion (display only) ----------
factor = rate / (31.1035 if unit == "gram" else 1.0)
sym = SYMBOLS.get(code, code + " ")
money = lambda v: f"{sym}{v:,.2f}"
ylabel = f"Price ({code} per {unit})"
PRICE_COLS = ["Price", "Open", "High", "Low"]
dfd = df.copy(); dfd[PRICE_COLS] = dfd[PRICE_COLS] * factor
testd = test.copy(); testd[["Target", "Pred"]] = testd[["Target", "Pred"]] * factor
scd = pd.DataFrame(sc).T; scd[["MAE", "RMSE"]] = scd[["MAE", "RMSE"]] * factor
mae = sc["Model"]["MAE"] * factor


def line(data, ytitle, h=380):
    long = data.melt("Date", var_name="Series", value_name="Value")
    return (alt.Chart(long).mark_line(strokeWidth=2)
            .encode(x=alt.X("Date:T", title=None),
                    y=alt.Y("Value:Q", scale=alt.Scale(zero=False), title=ytitle),
                    color=alt.Color("Series:N", legend=alt.Legend(orient="top", title=None),
                                    scale=alt.Scale(range=["#C9A227", "#4C78A8"])))
            .properties(height=h).interactive())


def parse_date(text):
    try:
        t = pd.to_datetime(text.strip(), dayfirst=True)
        return None if pd.isna(t) else t.normalize()
    except Exception:
        return None


# =============== PAGES ===============
if page == "🏠 Dashboard":
    st.title("🪙 Gold Price Dashboard")
    st.caption("Linear regression forecasts the next gold price, tested on unseen recent days. Student project, not investment advice.")

    with st.form("dash_search"):
        s1, s2 = st.columns([5, 1])
        q = s1.text_input("Search", placeholder="🔍 Search a date, e.g. 2025-03-14 or 14/03/2025, "
                          "to see that day's price (future dates show a forecast)",
                          label_visibility="collapsed")
        s2.form_submit_button("Search", use_container_width=True)
    if q.strip():
        t = parse_date(q)
        first, lastd = df["Date"].min(), df["Date"].max()
        if t is None:
            st.error("I couldn't read that date. Try 2025-03-14 or 14/03/2025.")
        elif t < first:
            st.warning(f"No data before {first:%d %b %Y}.")
        elif t <= lastd:
            r = dfd[dfd["Date"] <= t].iloc[-1]
            if r["Date"] != t:
                st.info(f"No trading on {t:%d %b %Y} (weekend or holiday). Showing the previous trading day, {r['Date']:%d %b %Y}.")
            chg = df.loc[df["Date"] == r["Date"], "Change"].iloc[0]
            x1, x2, x3, x4, x5 = st.columns(5)
            x1.metric(f"Close, {r['Date']:%d %b %Y}", money(r["Price"]), f"{chg:+.2f}%")
            x2.metric("Open", money(r["Open"])); x3.metric("High", money(r["High"])); x4.metric("Low", money(r["Low"]))
            x5.metric("Unit", f"{code}/{unit}")
        else:
            fl = forecast(df, 90)
            fl[["Forecast", "Low", "High"]] = fl[["Forecast", "Low", "High"]] * factor
            if t > fl["Date"].max():
                st.warning(f"Forecasts go up to {fl['Date'].max():%d %b %Y} (90 trading days). Try an earlier date.")
            else:
                r = fl[fl["Date"] <= t].iloc[-1]
                y1, y2 = st.columns(2)
                y1.metric(f"Forecast for {r['Date']:%d %b %Y}", money(r["Forecast"]))
                y2.metric("Likely range (95%)", f"{sym}{r['Low']:,.0f} to {sym}{r['High']:,.0f}")
                st.info("This is a forecast, not a real price.")

    st.markdown(f'<div class="bigcard"><div class="lab">Tomorrow\'s predicted gold price &nbsp;·&nbsp; '
                f'{nxt:%a %d %b %Y}</div><div class="num">{money(pred * factor)}</div>'
                f'<div class="sub">{"▲" if pred >= last["Price"] else "▼"} {(pred - last["Price"]) * factor:+,.2f} '
                f'vs last price {money(last["Price"] * factor)} ({last["Date"]:%d %b %Y}) &nbsp;·&nbsp; '
                f'typical miss about ±{money(mae)} &nbsp;·&nbsp; {code} per {unit}</div></div>',
                unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Last known price", money(last["Price"] * factor), f"{last['Date']:%d %b %Y}", delta_color="off")
    c2.metric("Model R² (test)", f"{sc['Model']['R2']:.3f}", f"{sc['Model']['R2'] - sc['Tomorrow = today']['R2']:+.3f} vs naive")
    c3.metric("Average error (MAE)", money(mae))
    c4.metric("Buy rule vs hold", f"{strat:.3f}", f"{(strat - hold) * 100:+.1f}% vs {hold:.3f}")

    st.subheader("Last 90 days and tomorrow's prediction")
    hist = dfd.tail(90)[["Date", "Price"]].rename(columns={"Price": "Gold price"})
    dot = alt.Chart(pd.DataFrame({"Date": [nxt], "Value": [pred * factor]})).mark_point(
        size=160, filled=True, color="#D1495B").encode(x="Date:T", y="Value:Q")
    st.altair_chart((line(hist, ylabel, 320) + dot), use_container_width=True)
    st.caption("The red dot is tomorrow's prediction. Use the menu on the left to open the other pages.")

elif page == "📈 Price history":
    st.header("📈 Price history")
    dmin, dmax = dfd["Date"].min().date(), dfd["Date"].max().date()
    with st.form("search_form"):
        f1, f2, f3 = st.columns([2, 2, 1])
        start = f1.date_input("From date", value=dmin, min_value=dmin, max_value=dmax)
        end = f2.date_input("To date", value=dmax, min_value=dmin, max_value=dmax)
        f3.write("")
        f3.form_submit_button("🔍 Search", use_container_width=True)
    sel = dfd[(dfd["Date"].dt.date >= start) & (dfd["Date"].dt.date <= end)]
    if start > end:
        st.error("The 'From' date must be before the 'To' date.")
    elif sel.empty:
        st.warning("No trading days in this range. Try other dates (weekends and holidays have no price).")
    else:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric(f"Price on {sel['Date'].iloc[0]:%d %b %Y}", money(sel["Price"].iloc[0]))
        m2.metric(f"Price on {sel['Date'].iloc[-1]:%d %b %Y}", money(sel["Price"].iloc[-1]),
                  f"{(sel['Price'].iloc[-1] / sel['Price'].iloc[0] - 1) * 100:+.1f}%")
        m3.metric("Highest", money(sel["Price"].max()))
        m4.metric("Lowest", money(sel["Price"].min()))
        st.altair_chart(line(sel[["Date", "Price"]].rename(columns={"Price": "Gold price"}), ylabel),
                        use_container_width=True)
        with st.expander(f"Daily prices ({len(sel)} trading days, {code} per {unit})"):
            st.dataframe(sel[["Date"] + PRICE_COLS].assign(Date=sel["Date"].dt.strftime("%d %b %Y")),
                         use_container_width=True, hide_index=True)
    st.caption(f"Data available: {dmin:%d %b %Y} to {dmax:%d %b %Y}. Scroll on the chart to zoom.")

elif page == "🎯 Model accuracy":
    st.header("🎯 Model accuracy")
    st.subheader("Actual vs predicted (unseen test days)")
    st.altair_chart(line(testd[["Date", "Target", "Pred"]].rename(
        columns={"Target": "Actual", "Pred": "Predicted"}), ylabel), use_container_width=True)
    left, right = st.columns([3, 2])
    with left:
        st.dataframe(scd.round(3), use_container_width=True)
        st.caption(f"MAE and RMSE are in {code} per {unit}. R² has no currency.")
    with right:
        st.info("The model beats 'tomorrow = today' only slightly, if at all. The high R² mostly "
                "comes from gold prices changing slowly.")
    with st.expander("What the model learned (coefficients)"):
        st.bar_chart(pd.Series(model.coef_, index=FEATURES))

elif page == "💰 Buy rule":
    st.header("💰 Buy rule vs buy-and-hold")
    st.altair_chart(line(bt.set_index("Date")[["Strategy", "BuyHold"]].reset_index().rename(
        columns={"Strategy": "Buy rule", "BuyHold": "Buy & hold"}), "Value of 1.0 invested"),
        use_container_width=True)
    a, b, c = st.columns(3)
    a.metric("Buy rule (start = 1)", f"{strat:.3f}")
    b.metric("Buy & hold", f"{hold:.3f}")
    c.metric("Number of trades", int(bt["Trades"].sum()))
    st.caption("Rule: hold gold for a day when the predicted rise is above the threshold, otherwise stay in cash. "
               "Change the thresholds under ⚙️ Buy rule settings in the sidebar. Results do not depend on the currency.")

elif page == "🔮 Forecast":
    st.header("🔮 Forecast the next trading days")
    n = st.slider("Days to forecast", 5, 60, 30)
    f = forecast(df, n)
    f[["Forecast", "Low", "High"]] = f[["Forecast", "Low", "High"]] * factor
    k1, k2, k3 = st.columns(3)
    k1.metric(f"Forecast for {f['Date'].iloc[-1]:%d %b %Y}", money(f["Forecast"].iloc[-1]),
              f"{f['Forecast'].iloc[-1] - dfd['Price'].iloc[-1]:+,.2f} vs last price")
    k2.metric("Likely range (95%)", f"{sym}{f['Low'].iloc[-1]:,.0f} to {sym}{f['High'].iloc[-1]:,.0f}")
    k3.metric("Last known price", money(dfd["Price"].iloc[-1]), f"{df['Date'].iloc[-1]:%d %b %Y}", delta_color="off")
    h = dfd.tail(120)[["Date", "Price"]].rename(columns={"Price": "Value"}).assign(Series="History")
    fc = f[["Date", "Forecast"]].rename(columns={"Forecast": "Value"}).assign(Series="Forecast")
    y = alt.Y("Value:Q", scale=alt.Scale(zero=False), title=ylabel)
    base = alt.Chart(pd.concat([h, fc])).mark_line(strokeWidth=2).encode(
        x=alt.X("Date:T", title=None), y=y,
        color=alt.Color("Series:N", legend=alt.Legend(orient="top", title=None),
                        scale=alt.Scale(domain=["History", "Forecast"], range=["#4C78A8", "#C9A227"])))
    band = alt.Chart(f).mark_area(opacity=0.2, color="#C9A227").encode(
        x="Date:T", y=alt.Y("Low:Q", scale=alt.Scale(zero=False)), y2="High:Q")
    st.altair_chart((band + base).properties(height=380), use_container_width=True)
    st.info(f"The forecast starts after the last date in your data ({df['Date'].iloc[-1]:%d %b %Y}). "
            "It uses only the last 5 prices, so it is nearly a straight line, and the shaded range "
            "widens because uncertainty grows each day.")

else:
    st.header("ℹ️ About")
    st.markdown("""
**How it works**
1. Clean the data and sort it oldest to newest.
2. Use today's Price, Open, High, Low, Change and recent prices to predict tomorrow's price.
3. Train on the oldest 80% of days, test on the newest 20%.
4. Compare with the naive guess "tomorrow = today".
5. Test a simple buy rule against buy-and-hold, with optional trading costs.

**Currency**
- The data is in US dollars per troy ounce (about 31.1 grams).
- The currency option only changes how prices are shown, using the rate you set.
- Real shop prices differ because of taxes, duties and margins.

**Limits**
- The model is only slightly better than the naive guess, and sometimes worse.
- The test period is short.
- The buy rule trades often, so costs can remove its advantage.
- This is a student project, not investment advice.
""")
