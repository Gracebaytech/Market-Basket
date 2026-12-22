from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from analytics import evaluate_three_month_average, report_is_recent


DATA_PATH = Path(__file__).parent / "data" / "nigeria_food_prices.csv"
REQUIRED_COLUMNS = {
    "countryiso3",
    "date",
    "admin1",
    "market",
    "category",
    "commodity",
    "unit",
    "pricetype",
    "currency",
    "price",
}

st.set_page_config(
    page_title="Market Basket | Nigeria Food Prices",
    layout="wide",
)


@st.cache_data
def load_prices(path: str) -> pd.DataFrame:
    data = pd.read_csv(path)
    missing_columns = REQUIRED_COLUMNS.difference(data.columns)
    if missing_columns:
        raise ValueError(
            "The price file is missing required columns: "
            + ", ".join(sorted(missing_columns))
        )

    data["date"] = pd.to_datetime(data["date"], errors="coerce")
    data["price"] = pd.to_numeric(data["price"], errors="coerce")
    data["month"] = data["date"].dt.to_period("M").dt.to_timestamp()
    for column in (
        "admin1",
        "market",
        "category",
        "commodity",
        "unit",
        "pricetype",
        "currency",
    ):
        data[column] = data[column].fillna("").astype(str).str.strip()
    data["market_display"] = data["market"].where(
        data["admin1"].eq(""), data["admin1"] + " / " + data["market"]
    )

    data = data[
        (data["countryiso3"] == "NGA")
        & data["date"].notna()
        & data["price"].gt(0)
        & data["currency"].ne("")
        & data["category"].ne("")
        & data["category"].str.casefold().ne("non-food")
        & data["commodity"].ne("")
    ].copy()
    if data.empty:
        raise ValueError("No valid Nigeria price observations were found in the data file.")
    return data


def options_for(data: pd.DataFrame, column: str) -> list[str]:
    return sorted(value for value in data[column].unique() if value)


def select_dimension(
    data: pd.DataFrame, column: str, label: str, key: str
) -> str:
    options = options_for(data, column)
    if not options:
        st.warning(f"No {label.lower()} are available for this selection.")
        st.stop()
    return st.selectbox(label, options, key=key)


def choose_price_dimensions(data: pd.DataFrame, key: str) -> pd.DataFrame:
    commodity = select_dimension(
        data, "commodity", "Food", f"{key}_commodity"
    )
    selected = data[data["commodity"] == commodity]
    currency = select_dimension(
        selected, "currency", "Currency", f"{key}_currency"
    )
    selected = selected[selected["currency"] == currency]
    unit = select_dimension(selected, "unit", "Reported unit", f"{key}_unit")
    selected = selected[selected["unit"] == unit]

    price_types = options_for(selected, "pricetype")
    if price_types:
        price_type = st.selectbox(
            "Price type", price_types, key=f"{key}_price_type"
        )
        selected = selected[selected["pricetype"] == price_type]
    return selected


try:
    prices = load_prices(str(DATA_PATH))
except FileNotFoundError:
    st.error(
        "The Nigeria price dataset is missing. See the project README for the "
        "official source and download instructions."
    )
    st.stop()
except ValueError as error:
    st.error(str(error))
    st.stop()

st.title("Market Basket")
st.markdown(
    "### What does a food budget buy in reported markets?\n"
    "Explore reported market prices, compare markets, and estimate the cost "
    "of a small basket using the latest available observations."
)

all_state_names = options_for(prices, "admin1")
latest_dataset_month = prices["month"].max()
all_state_latest_reports = prices.groupby("admin1")["date"].max().sort_index()

with st.sidebar:
    st.header("Explore")
    region_options = ["All reported states"] + all_state_names
    selected_region = st.selectbox("State", region_options)
    if selected_region != "All reported states":
        prices = prices[prices["admin1"] == selected_region].copy()
        st.caption(
            f"Latest report for {selected_region}: "
            f"{prices['date'].max():%b %Y}."
        )
    else:
        with st.expander("Latest report by state"):
            state_reports = (
                all_state_latest_reports.rename("Latest report")
                .reset_index()
                .rename(columns={"admin1": "State"})
            )
            state_reports["Latest report"] = state_reports[
                "Latest report"
            ].dt.strftime("%b %Y")
            st.dataframe(
                state_reports,
                hide_index=True,
                width="stretch",
            )

    st.divider()
    st.caption(
        "Prices are observations, not live quotes. Missing months are not "
        "filled, and the calculator uses each food's latest reported price."
    )
    st.markdown(
        "**Data:** [WFP Global Food Prices on HDX]"
        "(https://data.humdata.org/dataset/global-wfp-food-prices)"
    )
    st.caption("Source data is licensed CC BY-IGO 3.0. See README for attribution.")

if prices.empty:
    st.warning("There are no price observations for this state in the downloaded data.")
    st.stop()

first_date = prices["date"].min().date()
last_date = prices["date"].max().date()
st.caption(
    f"Nigeria subset | {len(prices):,} valid price observations | "
    f"reported dates: {first_date} to {last_date}"
)
st.caption(
    "States represented in this snapshot: "
    + ", ".join(all_state_names)
    + ". Coverage is uneven and is not nationally representative."
)

trends_tab, compare_tab, budget_tab = st.tabs(
    ["Price trends", "Compare markets", "Budget calculator"]
)

with trends_tab:
    st.subheader("How have reported prices changed?")
    trend_data = choose_price_dimensions(prices, "trend")
    markets = ["All markets"] + options_for(trend_data, "market_display")
    selected_market = st.selectbox("Market", markets, key="trend_market")
    if selected_market != "All markets":
        trend_data = trend_data[
            trend_data["market_display"] == selected_market
        ]

    market_month = trend_data.groupby(
        ["month", "market_display"], as_index=False
    )["price"].median()
    monthly = market_month.groupby("month")["price"].median().sort_index()
    if monthly.empty:
        st.info("No monthly observations are available for this selection.")
    else:
        latest_month = monthly.index[-1]
        latest_markets = market_month.loc[
            market_month["month"] == latest_month, "market_display"
        ].nunique()
        metric_columns = st.columns(3)
        metric_columns[0].metric(
            f"Latest monthly median per {trend_data['unit'].iloc[0]}",
            f"{monthly.iloc[-1]:,.2f} {trend_data['currency'].iloc[0]}",
        )
        metric_columns[1].metric("Markets reporting", f"{latest_markets:,}")
        metric_columns[2].metric("Months with observations", f"{len(monthly):,}")

        figure = go.Figure()
        figure.add_trace(
            go.Scatter(
                x=monthly.index,
                y=monthly.values,
                mode="lines+markers",
                name="Observed monthly median",
                line={"color": "#16765b", "width": 3},
            )
        )
        evaluation = evaluate_three_month_average(monthly)
        series_is_recent = report_is_recent(
            monthly.index[-1], latest_dataset_month
        )
        if evaluation is None:
            st.info(
                "Forecast withheld: at least 18 monthly observations are needed "
                "for the rolling backtest."
            )
        elif not series_is_recent:
            st.info(
                "Forecast withheld: this selection has no reported price in the "
                "most recent two months of the available data."
            )
        else:
            model_mae = evaluation["model_mae"]
            baseline_mae = evaluation["baseline_mae"]
            metric_columns = st.columns(3)
            metric_columns[0].metric(
                "3-month average backtest MAE",
                f"{model_mae:,.2f} {trend_data['currency'].iloc[0]} "
                f"per {trend_data['unit'].iloc[0]}",
            )
            metric_columns[1].metric(
                "Last-price baseline MAE",
                f"{baseline_mae:,.2f} {trend_data['currency'].iloc[0]} "
                f"per {trend_data['unit'].iloc[0]}",
            )
            if model_mae <= baseline_mae:
                forecast_month = monthly.index[-1] + pd.offsets.MonthBegin(1)
                forecast = evaluation["forecast"]
                figure.add_trace(
                    go.Scatter(
                        x=[monthly.index[-1], forecast_month],
                        y=[monthly.iloc[-1], forecast],
                        mode="lines+markers",
                        name="Experimental estimate",
                        line={"color": "#c77a19", "dash": "dot", "width": 2},
                    )
                )
                metric_columns[2].metric(
                    "Experimental next-month estimate",
                    f"{forecast:,.2f} {trend_data['currency'].iloc[0]} "
                    f"per {trend_data['unit'].iloc[0]}",
                )
                st.caption(
                    "The estimate is the mean of the last three reported monthly "
                    "medians. Backtest MAE is measured over the last three reported "
                    "months; it is not a guarantee or an official forecast."
                )
            else:
                metric_columns[2].metric(
                    "Forecast", "Not shown: baseline performed better"
                )
                st.caption(
                    "The three-month average did not beat the last-observation "
                    "baseline in the recent rolling backtest, so no forecast is shown."
                )

        figure.update_layout(
            xaxis_title="Month",
            yaxis_title=(
                f"Median reported price ({trend_data['currency'].iloc[0]} "
                f"per {trend_data['unit'].iloc[0]})"
            ),
            hovermode="x unified",
            legend_title_text="",
            margin={"t": 20, "b": 10},
        )
        st.plotly_chart(figure, width="stretch")
        st.caption(
            "Monthly medians are calculated from available reports. No missing "
            "prices are interpolated."
        )

with compare_tab:
    st.subheader("Which markets reported lower prices?")
    comparison_data = choose_price_dimensions(prices, "compare")
    comparison_data = comparison_data.dropna(subset=["month"])
    available_months = sorted(comparison_data["month"].unique())
    if not available_months:
        st.info("No dated observations are available for this selection.")
    else:
        month_labels = [month.strftime("%Y-%m") for month in available_months]
        selected_label = st.selectbox(
            "Reporting month", month_labels, index=len(month_labels) - 1
        )
        selected_month = pd.Timestamp(f"{selected_label}-01")
        month_data = comparison_data[
            comparison_data["month"] == selected_month
        ]
        market_prices = (
            month_data.groupby("market_display", as_index=False)["price"]
            .median()
            .sort_values("price")
        )
        market_options = market_prices["market_display"].tolist()
        selected_markets = st.multiselect(
            "Markets to show",
            market_options,
            default=market_options[: min(12, len(market_options))],
        )
        shown = market_prices[
            market_prices["market_display"].isin(selected_markets)
        ]
        if shown.empty:
            st.info("Choose at least one market to see the comparison.")
        else:
            figure = px.bar(
                shown,
                x="price",
                y="market_display",
                orientation="h",
                labels={
                    "price": (
                        f"Median price ({comparison_data['currency'].iloc[0]} "
                        f"per {comparison_data['unit'].iloc[0]})"
                    ),
                    "market_display": "Market",
                },
                color="price",
                color_continuous_scale=["#8dc6a7", "#16765b"],
            )
            figure.update_layout(
                yaxis={"categoryorder": "total ascending"},
                coloraxis_showscale=False,
                margin={"t": 20, "b": 10},
            )
            st.plotly_chart(figure, width="stretch")
            st.dataframe(
                shown.rename(
                    columns={
                        "market_display": "Market",
                        "price": "Median reported price",
                    }
                ),
                hide_index=True,
                width="stretch",
            )
            st.caption(
                "Comparison is limited to the same food, unit, currency, price "
                "type, state filter, and reporting month."
            )

with budget_tab:
    st.subheader("Estimate a basket from reported market prices")
    location_data = prices[prices["market_display"].ne("")]
    market_options = options_for(location_data, "market_display")
    if not market_options:
        st.info("There are no named markets available for this state selection.")
    else:
        selected_budget_market = st.selectbox(
            "Market", market_options, key="budget_market"
        )
        market_data = location_data[
            location_data["market_display"] == selected_budget_market
        ]
        selected_currency = select_dimension(
            market_data, "currency", "Currency", "budget_currency"
        )
        market_data = market_data[market_data["currency"] == selected_currency]
        price_types = options_for(market_data, "pricetype")
        if price_types:
            selected_price_type = st.selectbox(
                "Price type", price_types, key="budget_price_type"
            )
            market_data = market_data[
                market_data["pricetype"] == selected_price_type
            ]

        food_options = options_for(market_data, "commodity")
        if not food_options:
            st.info("No foods with prices are available for this market and currency.")
        else:
            selected_foods = st.multiselect(
                "Foods for your basket",
                food_options,
                default=food_options[: min(3, len(food_options))],
            )
            basket_rows: list[dict[str, object]] = []
            if selected_foods:
                for index, food in enumerate(selected_foods):
                    food_data = market_data[market_data["commodity"] == food]
                    units = options_for(food_data, "unit")
                    if not units:
                        continue
                    unit = st.selectbox(
                        f"Reported unit for {food}",
                        units,
                        key=f"budget_unit_{index}",
                    )
                    unit_data = food_data[food_data["unit"] == unit]
                    monthly_food = (
                        unit_data.groupby("month")["price"].median().sort_index()
                    )
                    if monthly_food.empty:
                        continue
                    latest_month = monthly_food.index[-1]
                    unit_price = float(monthly_food.iloc[-1])
                    quantity = st.number_input(
                        f"Quantity of {food} ({unit})",
                        min_value=0.0,
                        value=1.0,
                        step=1.0,
                        key=f"budget_quantity_{index}",
                    )
                    price_column = f"Latest price ({selected_currency})"
                    cost_column = f"Estimated cost ({selected_currency})"
                    basket_rows.append(
                        {
                            "Food": food,
                            "Quantity": quantity,
                            "Reported unit": unit,
                            price_column: unit_price,
                            "Price month": latest_month.strftime("%Y-%m"),
                            cost_column: quantity * unit_price,
                        }
                    )
            if basket_rows:
                st.dataframe(
                    pd.DataFrame(basket_rows),
                    hide_index=True,
                    width="stretch",
                    column_config={
                        price_column: st.column_config.NumberColumn(
                            format="%.2f"
                        ),
                        cost_column: st.column_config.NumberColumn(
                            format="%.2f"
                        ),
                    },
                )
                total = sum(float(row[cost_column]) for row in basket_rows)
                budget = st.number_input(
                    f"Your budget ({selected_currency})",
                    min_value=0.0,
                    value=50000.0,
                    step=1000.0,
                )
                total_column, balance_column = st.columns(2)
                total_column.metric(
                    "Estimated basket total", f"{total:,.2f} {selected_currency}"
                )
                if budget >= total:
                    balance_column.metric(
                        "Remaining", f"{budget - total:,.2f} {selected_currency}"
                    )
                else:
                    balance_column.metric(
                        "Over budget", f"{total - budget:,.2f} {selected_currency}"
                    )
                st.caption(
                    "Each line uses the latest available monthly median for that "
                    "food at this market. Price months may differ; check the dates "
                    "before relying on the total."
                )
            else:
                st.info("Choose at least one food to calculate a basket.")
