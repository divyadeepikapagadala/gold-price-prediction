"""Run: python gold_analysis.py "xauusd*.csv"   -> prints results, saves 2 charts.
You can give one file, several files, or a pattern like "xauusd*.csv"."""
import glob, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from gold_common import *

args = sys.argv[1:] or ["xauusd*.csv"]
paths = sorted(p for a in args for p in glob.glob(a))
if not paths:
    sys.exit("No CSV files found. Run this in the folder that holds your gold CSV files.")
print("Files used:", ", ".join(paths))
df = load_data(paths)
print(f"Data from {df['Date'].min():%d %b %Y} to {df['Date'].max():%d %b %Y}")
d = make_features(df)
model, train, test, sc = train_and_test(d)

print(f"Rows: {len(df)}  Train: {len(train)}  Test: {len(test)}")
print(pd.DataFrame(sc).T.round(3))
print("\nCoefficients:")
print(pd.Series(model.coef_, index=FEATURES).round(4))

bt = backtest(test, 0.0)
print(f"\nBuy rule final value: {bt['Strategy'].iloc[-1]:.3f}  |  Buy & hold: {bt['BuyHold'].iloc[-1]:.3f}  (start = 1.0)")
print(f"Days in market: {bt['Signal'].mean():.0%}")

plt.figure(figsize=(10, 4))
plt.plot(df["Date"], df["Price"]); plt.title("Gold price over time"); plt.tight_layout()
plt.savefig("chart_gold_history.png")

# ---- paper figures (single-column width, high resolution) ----
plt.rcParams.update({"font.size": 8})
fig, ax = plt.subplots(figsize=(3.5, 2.3))
ax.plot(test["Date"], test["Target"], label="Actual", lw=1)
ax.plot(test["Date"], test["Pred"], label="Predicted", lw=1, alpha=.85)
ax.set_ylabel("Gold price (USD per troy oz)"); ax.legend(frameon=False); ax.grid(alpha=.3)
fig.autofmt_xdate(); fig.tight_layout(); fig.savefig("chart_actual_vs_pred.png", dpi=300)

b0, b1 = backtest(test, 0.0, 0.0), backtest(test, 0.0, 0.1)
fig, ax = plt.subplots(figsize=(3.5, 2.3))
ax.plot(b0["Date"], b0["Strategy"], label="Buy rule, 0% fee", lw=1)
ax.plot(b1["Date"], b1["Strategy"], label="Buy rule, 0.1% fee", lw=1)
ax.plot(b0["Date"], b0["BuyHold"], label="Buy and hold", lw=1, ls="--")
ax.set_ylabel("Value of 1.0 invested"); ax.legend(frameon=False); ax.grid(alpha=.3)
fig.autofmt_xdate(); fig.tight_layout(); fig.savefig("chart_buy_rule.png", dpi=300)
print("\nSaved: chart_gold_history.png, chart_actual_vs_pred.png, chart_buy_rule.png")

print("\nEffect of trading cost (fee % per buy or sell):")
for c in [0, 0.05, 0.1, 0.2]:
    b = backtest(test, 0.0, c)
    print(f"  cost {c:>4}%  buy rule {b['Strategy'].iloc[-1]:.3f}  buy&hold {b['BuyHold'].iloc[-1]:.3f}  trades {int(b['Trades'].sum())}")
