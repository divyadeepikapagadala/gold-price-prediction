"""Shared code: clean the gold file, build features, train, test, backtest."""
import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

FEATURES = ["Price", "Open", "High", "Low", "Change", "Price_lag1", "Price_lag2", "MA5"]


def _num(s):
    return pd.to_numeric(s.astype(str).str.replace(",", "", regex=False), errors="coerce")


def _find(cols, names):
    for n in names:
        if n in cols:
            return cols[n]
    return None


def _read_one(src):
    raw = pd.read_csv(src, encoding="utf-8-sig")
    cols = {str(c).strip().lower(): c for c in raw.columns}
    dcol = _find(cols, ["date", "time", "timestamp", "datetime", "time_utc", "day"])
    if dcol is None:
        raise ValueError("No date column found. Columns in this file: " + ", ".join(map(str, raw.columns)))
    if "change %" in cols:  # format: Date, Price, Open, High, Low, Vol., Change %
        out = pd.DataFrame({"Date": pd.to_datetime(raw[dcol])})
        for c in ["Price", "Open", "High", "Low"]:
            out[c] = _num(raw[cols[c.lower()]])
        out["Change"] = _num(raw[cols["change %"]].astype(str).str.replace("%", "", regex=False))
        return out
    ccol = _find(cols, ["close", "price", "adj close", "close price", "last"])
    if ccol is None:
        raise ValueError("No price/close column found. Columns in this file: " + ", ".join(map(str, raw.columns)))
    price = _num(raw[ccol])
    out = pd.DataFrame({"Date": pd.to_datetime(raw[dcol], utc=True).dt.tz_localize(None).dt.normalize(),
                        "Price": price})
    for c in ["Open", "High", "Low"]:
        k = _find(cols, [c.lower()])
        out[c] = _num(raw[k]) if k else price
    out = out.sort_values("Date")
    out["Change"] = out["Price"].pct_change() * 100
    return out


def load_data(src):
    """src: one CSV (path or file) or a list of CSVs. Returns clean data, oldest first."""
    srcs = list(src) if isinstance(src, (list, tuple)) else [src]
    df = pd.concat([_read_one(s) for s in srcs]).drop_duplicates("Date")
    df = df.sort_values("Date").dropna(subset=["Price"]).reset_index(drop=True)
    return df[["Date", "Price", "Open", "High", "Low", "Change"]].ffill().dropna().reset_index(drop=True)


def make_features(df):
    d = df.copy()
    d["Price_lag1"] = d["Price"].shift(1)
    d["Price_lag2"] = d["Price"].shift(2)
    d["MA5"] = d["Price"].rolling(5).mean()
    d["Target"] = d["Price"].shift(-1)  # tomorrow's price
    return d.dropna(subset=FEATURES).reset_index(drop=True)


def split(d, test_frac=0.2):
    cut = int(len(d) * (1 - test_frac))  # oldest 80% train, newest 20% test
    return d.iloc[:cut].copy(), d.iloc[cut:].copy()


def train_and_test(d):
    train, test = split(d)
    train_ok = train.dropna(subset=["Target"])
    test = test.dropna(subset=["Target"]).copy()
    model = LinearRegression().fit(train_ok[FEATURES], train_ok["Target"])
    test["Pred"] = model.predict(test[FEATURES])
    test["Naive"] = test["Price"]  # baseline: tomorrow = today

    def scores(p):
        y = test["Target"]
        return {"MAE": mean_absolute_error(y, p),
                "RMSE": float(np.sqrt(mean_squared_error(y, p))),
                "R2": r2_score(y, p)}

    return model, train_ok, test, {"Model": scores(test["Pred"]), "Tomorrow = today": scores(test["Naive"])}


def backtest(test, threshold_pct=0.0, cost_pct=0.0):
    """Hold gold for one day when predicted rise > threshold_pct %, else cash.
    cost_pct = fee in % charged each time the position changes (buy or sell)."""
    t = test.copy()
    t["Signal"] = ((t["Pred"] / t["Price"] - 1) * 100 > threshold_pct).astype(int)
    t["Day_return"] = t["Target"] / t["Price"] - 1
    trades = t["Signal"].diff().abs().fillna(t["Signal"])  # 1 whenever we buy or sell
    t["Strategy"] = (1 + t["Signal"] * t["Day_return"] - trades * cost_pct / 100).cumprod()
    hold_cost = pd.Series(0.0, index=t.index)
    hold_cost.iloc[0] = cost_pct / 100  # buy & hold pays once, at the start
    t["BuyHold"] = (1 + t["Day_return"] - hold_cost).cumprod()
    t["Trades"] = trades
    return t


def forecast(df, days=30, lags=5):
    """Forecast the next `days` trading days from past prices only (recursive).
    Returns Date, Forecast and a Low/High range that widens with time."""
    p = df["Price"].reset_index(drop=True)
    X = pd.concat([p.shift(i) for i in range(lags)], axis=1)
    X.columns = [f"L{i}" for i in range(lags)]
    y = p.shift(-1)
    ok = X.notna().all(axis=1) & y.notna()
    m = LinearRegression().fit(X[ok], y[ok])
    sigma = float(np.std(y[ok] - m.predict(X[ok])))  # typical one-day error
    hist = list(p.iloc[-lags:][::-1])  # latest price first
    out = []
    for _ in range(days):
        nxt = float(m.predict(pd.DataFrame([hist[:lags]], columns=X.columns))[0])
        out.append(nxt)
        hist = [nxt] + hist
    dates = pd.bdate_range(df["Date"].iloc[-1] + pd.Timedelta(days=1), periods=days)
    f = pd.DataFrame({"Date": dates, "Forecast": out})
    width = 1.96 * sigma * np.sqrt(np.arange(1, days + 1))
    f["Low"], f["High"] = f["Forecast"] - width, f["Forecast"] + width
    return f
