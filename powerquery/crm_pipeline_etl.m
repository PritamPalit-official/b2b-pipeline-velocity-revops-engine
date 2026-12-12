// ============================================================================
// Maven CRM B2B Pipeline Velocity, Stage-Leakage & Aging Alert Power Query ETL
// Source files: data/raw/sales_pipeline.csv, sales_teams.csv, products.csv
// ============================================================================
let
    // Parameter: Root data folder (override in Power BI / Excel Workbook Parameters)
    RawDataFolder = "C:\\data\\raw\\",

    // 1. Load Sales Pipeline Opportunities
    PipelineRaw = Csv.Document(
        File.Contents(RawDataFolder & "sales_pipeline.csv"),
        [Delimiter=",", Columns=8, Encoding=65001, QuoteStyle=QuoteStyle.None]
    ),
    PipelineHeaders = Table.PromoteHeaders(PipelineRaw, [PromoteAllScalars=true]),
    PipelineTyped = Table.TransformColumnTypes(
        PipelineHeaders,
        {
            {"opportunity_id", type text},
            {"sales_agent", type text},
            {"product", type text},
            {"account", type text},
            {"deal_stage", type text},
            {"engage_date", type date},
            {"close_date", type date},
            {"close_value", type number}
        }
    ),
    // Normalize known Maven CRM product naming variance ("GTXPro" -> "GTX Pro")
    PipelineCleanProduct = Table.ReplaceValue(
        PipelineTyped,
        "GTXPro",
        "GTX Pro",
        Replacer.ReplaceValue,
        {"product"}
    ),

    // 2. Load Sales Teams Hierarchy (Agent -> Manager -> Regional Office)
    TeamsRaw = Csv.Document(
        File.Contents(RawDataFolder & "sales_teams.csv"),
        [Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]
    ),
    TeamsTyped = Table.TransformColumnTypes(
        Table.PromoteHeaders(TeamsRaw, [PromoteAllScalars=true]),
        {
            {"sales_agent", type text},
            {"manager", type text},
            {"regional_office", type text}
        }
    ),

    // 3. Load Product Catalog & Derive Product Tier
    ProductsRaw = Csv.Document(
        File.Contents(RawDataFolder & "products.csv"),
        [Delimiter=",", Columns=3, Encoding=65001, QuoteStyle=QuoteStyle.None]
    ),
    ProductsTyped = Table.TransformColumnTypes(
        Table.PromoteHeaders(ProductsRaw, [PromoteAllScalars=true]),
        {
            {"product", type text},
            {"series", type text},
            {"sales_price", type number}
        }
    ),
    ProductsWithTier = Table.AddColumn(
        ProductsTyped,
        "product_tier",
        each if [series] = "GTK" then "Enterprise"
             else if [series] = "GTX" then "Mid-Market"
             else if [series] = "MG" then "Core"
             else "Mid-Market",
        type text
    ),

    // 4. Join Pipeline + Teams + Products
    JoinedTeams = Table.NestedJoin(
        PipelineCleanProduct, {"sales_agent"},
        TeamsTyped, {"sales_agent"},
        "TeamDim", JoinKind.LeftOuter
    ),
    ExpandedTeams = Table.ExpandTableColumn(
        JoinedTeams, "TeamDim", {"manager", "regional_office"}, {"manager", "regional_office"}
    ),
    JoinedProducts = Table.NestedJoin(
        ExpandedTeams, {"product"},
        ProductsWithTier, {"product"},
        "ProdDim", JoinKind.LeftOuter
    ),
    ExpandedProducts = Table.ExpandTableColumn(
        JoinedProducts, "ProdDim", {"series", "product_tier", "sales_price"}, {"series", "product_tier", "sales_price"}
    ),

    // 5. Compute Qualification, Cycle Duration, Open Deal Age, and Stalled Alert (>45d)
    AsOfDate = #date(2024, 12, 31),
    AddedQualified = Table.AddColumn(
        ExpandedProducts,
        "is_qualified",
        each if List.Contains({"Engaging", "Won", "Lost"}, [deal_stage]) then 1 else 0,
        Int64.Type
    ),
    AddedCycleDays = Table.AddColumn(
        AddedQualified,
        "closed_cycle_days",
        each if ([deal_stage] = "Won" or [deal_stage] = "Lost") and [engage_date] <> null and [close_date] <> null
             then List.Max({1, Duration.Days([close_date] - [engage_date])})
             else null,
        Int64.Type
    ),
    AddedOpenAge = Table.AddColumn(
        AddedCycleDays,
        "open_deal_age_days",
        each if [deal_stage] = "Engaging" and [engage_date] <> null
             then List.Max({0, Duration.Days(AsOfDate - [engage_date])})
             else null,
        Int64.Type
    ),
    AddedAgingAlert = Table.AddColumn(
        AddedOpenAge,
        "aging_status",
        each if [deal_stage] <> "Engaging" then "N/A"
             else if [open_deal_age_days] > 45 then "STALLED"
             else "On-Track",
        type text
    ),
    AddedOpenPipeValue = Table.AddColumn(
        AddedAgingAlert,
        "open_pipeline_value",
        each if [deal_stage] = "Engaging" then [sales_price] else 0,
        type number
    )
in
    AddedOpenPipeValue
