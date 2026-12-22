# Market Basket

An interactive Nigeria food-price explorer built with Streamlit. It provides
price trends, same-month market comparisons, and a basket calculator using
reported WFP prices.

## Run locally

1. Install Python 3.10 or later.
2. From this project folder, create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

3. Install dependencies and launch the app:

   ```powershell
   pip install -r requirements.txt
   streamlit run app.py
   ```

The app expects the Nigeria-only CSV at `data/nigeria_food_prices.csv`.
The included file is a subset of the WFP yearly CSV resources for 2021-2026,
covering 13 states. Use the state selector and the "Latest report by state"
panel to check how recent each state's observations are. For most states
outside Adamawa, Borno, and Yobe, the latest report in this snapshot is from
January 2023; do not treat those historical prices as current market quotes.

## Data source and attribution

World Food Programme (WFP), **Global - Food Prices**, published through the
Humanitarian Data Exchange (HDX):
<https://data.humdata.org/dataset/global-wfp-food-prices>

The source dataset describes country, market, commodity, price, currency, and
unit data and is licensed under **Creative Commons Attribution for
Intergovernmental Organisations 3.0 (CC BY-IGO 3.0)**:
<https://creativecommons.org/licenses/by/3.0/igo/legalcode>

This project filters source rows to Nigeria (`countryiso3 = NGA`) and includes
the reported local price, date, location, commodity, unit, price type, and
currency fields. The dashboard excludes the source's `non-food` category
(including fuel). The snapshot covers only the states and months listed in
`data/ATTRIBUTION.txt`; it is not nationally representative. The source is
updated periodically; the included CSV is a snapshot, not a live feed.

## How to read the charts

- Trend values are monthly medians of reported prices; missing months are not
  interpolated.
- Market comparisons use the same selected food, unit, currency, price type,
  state filter, and reporting month.
- Basket line items use each food's latest available monthly median at the
  selected market. The displayed price month may differ between foods.
- A one-month estimate is only shown when at least 18 observations are
  available and a trailing three-observation average does at least as well as
  a last-observation baseline in a rolling backtest over the last three
  reported months, and the selected series has recent reports. MAE is shown in
  the source currency. This small-sample comparison is exploratory, not a
  guarantee.

## Tests

```powershell
python -m unittest discover -s tests
```
