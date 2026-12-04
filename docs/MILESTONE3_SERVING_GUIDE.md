# Milestone 3 serving and analytics guide

95-815, SecB2 Group 07. This guide supports the data demonstration and the team's report and presentation. Part E asks for clearly defined serving datasets, a downstream analysis tool and findings that answer the project questions. We use the existing PostgreSQL and MongoDB deployments with Python for analysis and Matplotlib for figures. The [executed notebook](../notebooks/Milestone3_Serving_and_Analysis.ipynb) includes the experiment rationale, methods and results. The [HTML copy](../reports/milestone3/Milestone3_Serving_and_Analysis.html) opens in a browser with its outputs embedded.

## Open the data in the tools you already use

| Tool | Where to open | What to show |
|---|---|---|
| PostgreSQL / pgAdmin | Host `ai-job-market-group07.c3ckyiegwuxb.us-east-2.rds.amazonaws.com`, port `5432`, database `ai_job_market`. Expand **Schemas → analytics → Tables**. | Open `dataset_catalog` first for names, row grains, keys, counts and intended use. `ad` and `ad_metro_pay` are good first previews. Table comments also appear in the table's properties. |
| MongoDB Atlas / Compass | Host `aijobmarketcluster.7irkp1a.mongodb.net`, database `ai_job_market`. Open collection `dataset_catalog`. | Each catalog entry has a row grain, purpose, document count and exact filter. Original records are in `raw_pages.payload.response.data`. Show a processed job in `clean_job_summaries` or an amount in `clean_pay_ranges`. |
| Jupyter / VS Code | Open the executed notebook. To run cells, select the repo's Python environment and install `requirements-notebook.txt`. | The default reads saved results. Set `LIVE = True` in the first cell to read the serving tables, recompute results and show the live catalog. |
| Browser / spreadsheet | Open the HTML walkthrough or a CSV under `reports/milestone3/`. | Use saved tables and figures without a database connection. In Excel or Sheets, import geographic and SOC codes as text and use the count columns as denominators. |

Use your authorized project connection settings. The saved notebook and browser routes also work for teammates or graders without credentials. The build grants read access to the new PostgreSQL tables to the existing named role that can read the earlier serving view. Database network access still applies to each teammate's client.

In **pgAdmin → Query Tool**, run:

```sql
SELECT relation_name, row_grain, primary_key_columns, row_count, useful_for
FROM analytics.dataset_catalog
ORDER BY relation_name;

SELECT a.title, a.role, p.metro_name, p.occupation_mapping,
       p.advertised_min_usd, p.advertised_max_usd, p.bls_annual_median_usd,
       round(p.midpoint_gap_pct, 1) AS midpoint_gap_pct
FROM analytics.ad_metro_pay p
JOIN analytics.ad a USING (batch_id, ad_id)
WHERE p.has_sampled_state_location
ORDER BY p.ad_id, p.metro_code
LIMIT 10;
```

In the **Atlas Data Explorer or Compass Filter box** for `raw_pages`, paste `{"source_snapshot":"hc_source_eea46d64c7da954d7bab"}`. For the processed collections add `"clean_version":"mc_e6b15bd4d4ef57ed176b"`. The collection guide keeps those filters in one place. To trace a pay range to its source, match its `raw_page_id` to a raw page `_id` and use the stored `record_index`, `posting_index` and `money_index`.

## What each serving table contains

| PostgreSQL table | One row represents | Rows in this release |
|---|---|---:|
| `analytics.release` | The published batch and source versions | 1 |
| `analytics.ad` | One source-linked ad group and its representative record | 2,815 |
| `analytics.ad_metro` | One ad group linked to one verified BLS metro | 6,748 |
| `analytics.metro_soc` | One observed metro × mapped BLS occupation | 378 |
| `analytics.ad_metro_pay` | One ad group × metro with a single comparable range | 1,072 |
| `analytics.ad_skill` | One ad group × mentioned dictionary skill | 11,171 |
| `analytics.role_skill_reference` | One role × dictionary skill, including zero O*NET matches | 126 |
| `analytics.ad_state_salary` | One ad group × queried state with an explicit location link | 4,211 |
| `analytics.dataset_catalog` | One entry per serving table | 8 |

The tables share `batch_id`. Join ad facts on `(batch_id, ad_id)` and BLS benchmarks on `(batch_id, metro_code, bls_soc)`. Count distinct ad groups before combining child tables. The representative employer is used for the employer sensitivity checks. Skills, geographies and pay evidence use member records across each group. `has_sampled_state_location` means an ad has a known location in a queried state within that metro, irrespective of the query that first surfaced the ad. It does not require that the matched salary listing sits on the same side of a state boundary. `has_explicit_remote_member` uses explicit evidence, and an unflagged ad can have unknown work arrangement.

MongoDB's collection guide complements the PostgreSQL serving release. MongoDB's job summaries and pay ranges are at provider-record and source-range grain. The PostgreSQL serving unit is the source-linked ad group, integrated with the BLS and O*NET references. Both systems retain links to the source snapshot.

## Analysis choices and results to consider

The [saved results](../reports/milestone3/analysis_run.json) use the same November 20, 2026 local acquisition as Milestone 2. We use counts, medians, observed distributions and sensitivity comparisons because the collection is title capped and covers ten selected states. A fitted model would introduce assumptions about which ads enter the sample and which salaries the provider can observe.

| Question | Result to consider | Figure and table |
|---|---|---|
| **Q1. Where are the sampled ads?** | New York has 507 ad groups with a sampled-state metro link. Washington has 376 and falls from second to ninth when its leading named employer is removed. For SOC 15-2051, Springfield's ratio is 280 per 1,000 based on 28 ad groups and 100 BLS workers. Show both the count and the denominator. The numerator also includes two titles mapped to this SOC by proxy. | [Metro volume](../reports/milestone3/figures/01_metro_volume.png), [volume table](../reports/milestone3/q1_metro_counts.csv), [employment context](../reports/milestone3/figures/02_metro_employment_context.png), [SOC table](../reports/milestone3/q1_metro_soc_intensity.csv) |
| **Q2. How do advertised ranges compare with BLS?** | Within the sampled-state metro footprint, 785 comparisons cover 692 groups. Direct-mapped data scientists have a median midpoint gap of +30.1% across 212 metro rows from 200 ad groups. Data engineers move from +18.6% to +9.2% with one vote per ad. Among metro/role cells with 20+ groups, San Francisco ML/AI engineers are +49.2% (29 ads, proxy), and Boston data/BI analysts are −24.1% (21 ads, proxy). The comparison covers select advertised ranges and BLS employment wages from different dates and populations. | [Role gaps](../reports/milestone3/figures/03_pay_benchmarks.png), [role table](../reports/milestone3/q2_pay_by_role.csv), [metro-by-role](../reports/milestone3/q2_pay_by_metro_role.csv), [sensitivity figure](../reports/milestone3/figures/04_pay_sensitivity.png), [sensitivity table](../reports/milestone3/q2_pay_sensitivity.csv) |
| **Q3. Which skills appear together, and which have a reference match?** | LLMs appear in 63.1% of 666 ML/AI-engineer groups and 62.4% of 101 AI-research-scientist groups. The alias has zero matches in the selected O*NET software examples for the mapped occupations. Python and PyTorch appear together in 53 of the 79 AI research scientist groups that mention either, a 0.67 Jaccard similarity. These are text mentions and dictionary matches. | [Skill heatmap](../reports/milestone3/figures/05_skill_mentions.png), [all 21 skills](../reports/milestone3/q3_skill_mentions.csv), [skill pairs](../reports/milestone3/q3_skill_pairs.csv) |
| **Q4. How does observed salary evidence vary by state and role?** | Observed evidence is 75.4% in Virginia (447 ad–state links) and 38.9% in Texas (481 links). A common mix of four supported roles gives 76.7% and 39.2%. Unresolved fields and missing local sources remain visible, so report the result as provider salary-field evidence. | [State evidence](../reports/milestone3/figures/06_state_salary_evidence.png), [state totals](../reports/milestone3/q4_state_coverage.csv), [state/role details](../reports/milestone3/q4_state_role_coverage.csv), [role weights](../reports/milestone3/q4_standardization_weights.csv) |

Use vector SVGs in `reports/milestone3/figures/` for resizing and PNGs for slides or screen recording. CSVs retain the full result sets, including sparse metro and state-role cells flagged with display floors. Keep the figures' counting units and caveats when quoting results. BLS OEWS describes employed workers and their wages. O*NET's software file contains reference examples by occupation. [BLS methodology and FAQ](https://www.bls.gov/oes/oes_ques.htm) · [O*NET Database](https://www.onetcenter.org/database.html)

## Reproduce or inspect

The [README](../README.md) lists the PowerShell commands in pipeline order. `build_analytics.py` publishes the serving transaction and MongoDB guide. `analyze_market.py` reads that release in a read-only transaction, calculates all four experiments, and writes tables and figures. `build_milestone3_demo.py` executes the saved-data notebook and exports HTML. Code for data processing precedes these commands in the README.

For a short live segment, show the original MongoDB page, the matching processed collection, the PostgreSQL catalog and one integrated salary row. For the analysis segment, choose one chart and explain its denominator plus the comparison that changes most under the sensitivity check.
