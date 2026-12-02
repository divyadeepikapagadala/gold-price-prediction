# Gold Price Prediction (Next-Day, Linear Regression)

Term Project 2, DA 378, IIT Guwahati BSc (Hons) Data Science and AI.

This project checks whether linear regression can predict tomorrow's gold price better than the simple guess "tomorrow equals today". It also tests a buy rule built on the prediction, with trading fees. It is a student project, not investment advice.

## Files
- `gold_common.py`: data cleaning, model, backtest and forecast
- `gold_analysis.py`: prints the results and saves the charts
- `gold_app.py`: Streamlit dashboard

## Data
Daily XAU/USD prices from MetalCharts (1,013 trading days, 3 January 2023 to 26 November 2026). The CSV files are not included here. Download the yearly files from MetalCharts and put them in the same folder as the code.

## How to run
```
pip install pandas numpy scikit-learn matplotlib streamlit
python gold_analysis.py "xauusd*.csv"
python -m streamlit run gold_app.py
```

## Main results (201 test days)
- Linear regression: MAE 59.43, RMSE 76.65, R2 0.957
- Simple guess (tomorrow = today): MAE 55.75, RMSE 72.45, R2 0.961
- The simple guess was better on all three measures.
- The buy rule's small edge over buy-and-hold disappeared at a fee of about 0.1% per trade.
