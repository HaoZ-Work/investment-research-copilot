from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlmodel import select

from app.db.database import AsyncSessionLocal
from app.models.catalog import (
    DatasetCatalog,
    DatasetCatalogSummaryRead,
    DatasetColumnRead,
    DatasetProfileRead,
    TickerCoverageRead,
)
from app.tools.db_tool import (
    check_data_freshness,
    describe_table,
    detect_price_anomalies,
    list_tickers,
)


async def list_dataset_catalog_entries(
    session: AsyncSession | None = None,
) -> list[DatasetCatalogSummaryRead]:
    if session is None:
        async with AsyncSessionLocal() as owned_session:
            return await list_dataset_catalog_entries(session=owned_session)

    result = await session.execute(
        select(DatasetCatalog).order_by(DatasetCatalog.table_name.asc())
    )
    datasets = result.scalars().all()

    rows: list[DatasetCatalogSummaryRead] = []
    for dataset in datasets:
        freshness = await check_data_freshness(dataset.table_name)
        rows.append(
            DatasetCatalogSummaryRead(
                table_name=dataset.table_name,
                display_name=dataset.display_name,
                description=dataset.description,
                owner_role=dataset.owner_role,
                business_domain=dataset.business_domain,
                row_count=freshness.get("total_rows", 0) or 0,
                latest_date=freshness.get("latest_date"),
                freshness_status=freshness.get("status", "unknown"),
                days_since_update=freshness.get("days_since_update"),
            )
        )
    return rows


async def get_dataset_catalog_profile(
    table_name: str,
    session: AsyncSession | None = None,
) -> DatasetProfileRead | None:
    if session is None:
        async with AsyncSessionLocal() as owned_session:
            return await get_dataset_catalog_profile(
                table_name=table_name,
                session=owned_session,
            )

    catalog = await session.get(DatasetCatalog, table_name)
    if not catalog:
        return None
    return await _build_profile(catalog, session)


async def _build_profile(
    catalog: DatasetCatalog,
    session: AsyncSession,
) -> DatasetProfileRead:
    table_info = await describe_table(catalog.table_name)
    if table_info.get("error"):
        raise ValueError(table_info["error"])

    freshness = await check_data_freshness(catalog.table_name)
    if freshness.get("error"):
        raise ValueError(freshness["error"])

    columns = [
        DatasetColumnRead(
            name=column["name"],
            type=column["type"],
            nullable=column["nullable"],
            default=column.get("default"),
            description=catalog.field_descriptions.get(column["name"]),
        )
        for column in table_info.get("columns", [])
    ]

    ticker_coverage: list[TickerCoverageRead] = []
    quality_summary: dict = {
        "missing_dates_total": 0,
        "anomaly_count_total": 0,
        "notes": [],
    }

    if catalog.table_name == "demo_prices":
        await _append_demo_prices_profile(
            session=session,
            ticker_coverage=ticker_coverage,
            quality_summary=quality_summary,
        )
        if freshness.get("status") == "stale":
            quality_summary["notes"].append(
                f"{catalog.table_name} is stale by freshness threshold."
            )
    else:
        quality_summary["notes"].append(
            "Detailed entity-level quality profiling is not configured for this table yet."
        )

    return DatasetProfileRead(
        table_name=catalog.table_name,
        display_name=catalog.display_name,
        description=catalog.description,
        owner_role=catalog.owner_role,
        business_domain=catalog.business_domain,
        default_time_column=catalog.default_time_column,
        default_entity_column=catalog.default_entity_column,
        row_count=table_info.get("row_count", 0) or 0,
        latest_date=freshness.get("latest_date"),
        freshness_status=freshness.get("status", "unknown"),
        days_since_update=freshness.get("days_since_update"),
        stale_threshold_days=freshness.get("stale_threshold_days"),
        columns=columns,
        ticker_coverage=ticker_coverage,
        sample_rows=table_info.get("sample", []),
        data_quality_summary=quality_summary,
    )


async def _append_demo_prices_profile(
    session: AsyncSession,
    ticker_coverage: list[TickerCoverageRead],
    quality_summary: dict,
) -> None:
    ticker_result = await list_tickers()
    calendar_result = await session.execute(
        text("SELECT DISTINCT date FROM demo_prices ORDER BY date")
    )
    benchmark_dates = [row[0].isoformat() for row in calendar_result]
    total_benchmark_dates = len(benchmark_dates)

    for item in ticker_result.get("tickers", []):
        ticker = item["ticker"]
        existing_result = await session.execute(
            text(
                "SELECT date FROM demo_prices WHERE ticker = :ticker ORDER BY date"
            ),
            {"ticker": ticker},
        )
        existing_dates = {row[0].isoformat() for row in existing_result}
        missing_count = len([
            day for day in benchmark_dates if day not in existing_dates
        ])
        coverage_pct = (
            round((len(existing_dates) / total_benchmark_dates) * 100, 2)
            if total_benchmark_dates > 0
            else 0.0
        )
        anomalies = await detect_price_anomalies(
            ticker=ticker,
            days=min(item["days"], 90),
        )
        anomaly_count = anomalies.get("anomaly_count", 0)
        quality_summary["missing_dates_total"] += missing_count
        quality_summary["anomaly_count_total"] += anomaly_count
        ticker_coverage.append(
            TickerCoverageRead(
                ticker=ticker,
                days=item["days"],
                from_date=item["from"],
                to_date=item["to"],
                coverage_pct=coverage_pct,
                missing_count=missing_count,
                anomaly_count=anomaly_count,
            )
        )

    if ticker_coverage:
        weakest = min(
            ticker_coverage,
            key=lambda row: row.coverage_pct if row.coverage_pct is not None else 0,
        )
        quality_summary["notes"].append(
            f"Lowest ticker coverage: {weakest.ticker} ({weakest.coverage_pct}%)."
        )
