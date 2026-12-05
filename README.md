# Mapping the U.S. AI Job Market

95-815 Data Engineering, Fall 2026, SecB2 Group 07. Collection, cleaning, serving and analysis for Milestones 2 and 3.

The project connects AI/data job postings with official occupational employment, wages and skill examples. The six role groups are data scientist, ML/AI engineer, data/BI analyst, data engineer, AI research scientist and AI product manager. Broad data roles are included as in the proposal; a data analyst posting does not necessarily involve AI.

## Start here for Milestone 3

| Task | Open |
|---|---|
| Walk through the serving tables and all four experiments | [Executed Milestone 3 notebook](notebooks/Milestone3_Serving_and_Analysis.ipynb) or [HTML with embedded outputs](reports/milestone3/Milestone3_Serving_and_Analysis.html) |
| Retrieve data in pgAdmin or MongoDB Atlas/Compass | [Milestone 3 serving guide](docs/MILESTONE3_SERVING_GUIDE.md). Start with PostgreSQL `analytics.dataset_catalog` or MongoDB `ai_job_market.dataset_catalog`. |
| Choose figures and tables for the report or recording | [Research questions and results index](docs/MILESTONE3_SERVING_GUIDE.md#analysis-choices-and-results-to-consider), [CSV tables](reports/milestone3/), and [PNG/SVG figures](reports/milestone3/figures/) |
| Inspect original sources and observe cleaning | [Milestone 2 notebook](notebooks/Milestone2_Data_Walkthrough.ipynb), [HTML walkthrough](reports/Milestone2_Data_Walkthrough.html), and [cleaned-data figures](docs/DATA_COLLECTION_AND_CLEANING_GUIDE.md#cleaned-data-figures) |
| Check validation and provenance | [Serving checks](reports/milestone3/serving_quality.json), [analysis release and checks](reports/milestone3/analysis_run.json), [Milestone 2 PostgreSQL QA](reports/data_quality.json), and [MongoDB QA](reports/mongodb_quality.json) |

Part E is covered by labeled serving tables, a reproducible Python analysis and figures answering geography, pay, skill and salary evidence questions. The serving release has 2,815 grouped ads. The analyses describe the November 2026 title-capped sample from ten queried states. The report and presentation can use the saved outputs without running code.

## Reproduce Milestone 3 on the existing databases

In PowerShell, open the repository root. If you need a new environment, run `py -3 -m venv .venv`. Use Python 3.11 or newer. Copy `.env.example` to `.env` on new setups and enter your authorized connection settings. To read the notebook offline, open the saved HTML or run the notebook with `LIVE = False`.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-notebook.txt
.\.venv\Scripts\python.exe scripts/build_analytics.py
.\.venv\Scripts\python.exe scripts/analyze_market.py
.\.venv\Scripts\python.exe scripts/build_milestone3_demo.py
```

1. [Build serving tables](scripts/build_analytics.py) runs [the serving SQL](sql/build_analytics.sql), verifies row grains, and publishes the PostgreSQL `analytics` snapshot in one transaction. It also publishes the MongoDB collection guide. Use `--postgres-only` for a SQL-only refresh. For cross-platform use, substitute the virtual environment's Python executable.
2. [Run the experiments](scripts/analyze_market.py) reads the published batch in one read-only transaction, checks the batch against the catalog, and confirms the active clean batch for accounts with audit access. [Figure code](scripts/plot_market_analysis.py) generates PNGs and SVGs from those same results.
3. [Build the walkthrough](scripts/build_milestone3_demo.py) executes the saved release demo and exports the browser copy. With `LIVE = True`, the notebook recalculates from the databases and reads their catalogs. Run these three steps after activating a different cleaned batch so the table release, exports and examples agree.

## What changed since Milestone 1

| Proposal | Milestone 2 implementation | Reason and effect |
|---|---|---|
| Adzuna Jobs API | **Headcount Labs Jobs API**, collected by `collect_headcount_state_safe.py` | The team changed the job source after encountering subscription/access costs. We use the already acquired Headcount pages; no additional paid requests were made during this audit. Do not claim Adzuna was ingested or that its pricing policy was independently established here. |
| Adzuna title/snippet JSON schema | Headcount field-state wrappers, descriptions, multiple locations, source postings and money arrays | The old Adzuna transformer cannot parse this schema. New file-based transformation retains query provenance and normalizes child records. Descriptions can be substantially fuller, but extraction failures remain missing. |
| Broad U.S. live job coverage | **Ten-state, title-capped snapshot**: PA, NY, CA, TX, WA, MA, IL, VA, GA, NC | Updated-first queries and a 1,000-record cap per search title produce a purposive sample. They cannot establish national vacancy totals, representative metro rankings or population salary-disclosure rates. Jobs can list additional states/countries. |
| BLS OEWS | **Retained**, pinned to May 2025 area estimates | Both metro (`MSA`) and nonmetro (`BOS`) files are preserved. The original loader chose the first workbook and loaded only nonmetro data; it now explicitly ingests both. Only metro rows form the primary metro benchmarks. |
| O*NET | **Retained**, pinned to release 31.0 | Occupation Data, Software Skills and Essential Skills are loaded as separate tables from one dataset. The remaining downloaded O*NET files stay in the raw archive; they are not claimed as additional independent datasets. |
| MongoDB raw JSON + PostgreSQL tables | **Both implemented:** `ai_job_market.raw_pages` in MongoDB; government raw cells and Headcount derivatives in PostgreSQL | MongoDB now performs actual initial aggregation cleaning into separate job/salary collections. Relational derivatives are retained as allowed by D17/D19; the JSON source remains semi-structured. Government-archive shared backup and individual teammate access still need confirmation. |
| Title-to-SOC mapping assumed fairly direct | One direct title mapping and five **explicit proxy mappings** in `config/role_mappings.csv` | O*NET `15-2051.01` is a detailed extension of BLS `15-2051`, not an independent six-digit BLS occupation. AI product managers → IT managers is especially approximate. |
| Adzuna predicted-salary exclusion | Headcount source-pay evidence, currency/period/range checks | Headcount has no equivalent `salary_is_predicted` field in these files. Do not copy Adzuna's flag or infer missing salary means nondisclosure. Main pay comparisons use unambiguous, annual USD source ranges. |
| Scheduled pulls and final analytics | Manual, resumable snapshot acquisition | Milestone 3 adds reproducible analysis and sensitivity comparisons using the existing snapshot. |

## Sources and storage

| Dataset | Original location | Raw PostgreSQL / document storage | Cleaned use |
|---|---|---|---|
| [BLS May 2025 OEWS](https://www.bls.gov/oes/tables.htm), [original ZIP](https://www.bls.gov/oes/special-requests/oesm25ma.zip) | `data/downloads/bls_2025_metro.zip`, `data/raw/bls_2025_metro/` | `raw.oews_metro`: **198,712 rows**, all 32 source columns as text plus file/release metadata | `clean.bls_oews`, `clean.bls_metro_benchmarks`: typed wages/employment, suppression flags, metro/SOC benchmarks |
| [O*NET 31.0](https://www.onetcenter.org/database.html), [original ZIP](https://www.onetcenter.org/dl_files/database/db_31_0_csv.zip) | `data/downloads/onet_31_0_csv.zip`, `data/raw/onet_31_0_csv/` | `raw.onet_occupation`: **1,016** rows; `raw.onet_software_skills`: **31,821**; `raw.onet_essential_skills`: **18,200** | Occupational descriptions, technology examples and contextual essential-skill ratings |
| [Headcount Labs Jobs API](https://headcountlabs.com/docs/) | `data/raw/headcount_10states/`: **251 page files, 5,635 occurrences, 3,705 distinct job IDs** | MongoDB database **`ai_job_market`**, collection **`raw_pages`**, holds original wrappers; `collection_manifests` holds source metadata. PostgreSQL `staging.*` holds versioned derivatives. | MongoDB `clean_job_summaries`: **3,705**; `clean_pay_ranges`: **27,771**. PostgreSQL retains **3,705** provider records / **2,815** source-linked analysis groups and reference joins. |

PostgreSQL suits typed tabular government data and SQL joins. Headcount's variable nested arrays, original field states and source-specific objects suit document storage. Flattened relational tables support analysis without repeatedly traversing those arrays. Original ZIPs, extracted files, checkpoint and API response wrappers are preserved independently of processed tables.

## Rebuild acquisition files and ingestion when needed

Use Python 3.11+ and a virtual environment. In this Windows workspace the runnable interpreter is `.venv\Scripts\python.exe`; the bare `python` command may resolve to the Windows Store alias.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
# On a new machine, copy .env.example to .env and enter credentials locally.
# Never overwrite an existing .env or commit credentials.
.\.venv\Scripts\python.exe scripts/download_sources.py
.\.venv\Scripts\python.exe scripts/ingest_reference.py
```

`download_sources.py` retrieves and verifies government archives. The Headcount snapshot comes from `collect_headcount_state_safe.py`; use the saved files under `data/raw/headcount_10states/` for reproduction. Our collection used ten states, nine title searches, pages of 25 and caps documented in the manifest. [Acquisition guide](docs/DATA_COLLECTION_AND_CLEANING_GUIDE.md#2-why-these-sources-and-how-collection-was-performed)

## Clean, transform and check the ingested data

```powershell
.\.venv\Scripts\python.exe scripts/transform_headcount.py
.\.venv\Scripts\python.exe scripts/ingest_headcount_mongo.py
.\.venv\Scripts\python.exe scripts/audit_data.py
.\.venv\Scripts\python.exe scripts/audit_mongodb.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

`DATABASE_URL` is needed for PostgreSQL processing; `MONGODB_URI`/`MONGODB_DB` are needed for MongoDB processing and the complete live notebook. `HEADCOUNT_API_KEY` is needed only for new acquisition. The existing PostgreSQL file-based path remains independently runnable. The downloader verifies existing extracted files against the retained ZIP and refuses to overwrite different files. BLS may block automated downloads; use the official page and preserve the resulting archive.

To regenerate the Milestone 2 cleaning notebook, install `requirements-notebook.txt` and run `.\.venv\Scripts\python.exe scripts/build_walkthrough.py` from the repository root. The coverage figures in section 12 also use the published `analytics` release for the active batch. The [data dictionary](docs/DATA_DICTIONARY.md) describes raw, staging and clean tables. [The Milestone 2 audit](docs/MILESTONE2_DATA_AUDIT.md) records the source and cleaning checks.

`ingest_reference.py` reconciles existing rows with every source cell before registering legacy loads, appends missing files and records checksums in `audit.source_files`. It never replaces raw tables. All BLS rows, occupation groups, missing/suppressed symbols and source columns remain in raw storage. `source_file` uses the existing repository path convention, and filenames/releases are part of provenance.

`transform_headcount.py` reads saved pages without calling the API or MongoDB. It records every query occurrence, deduplicates by canonical `job_id`, and selects the newest version by parsed source timestamps with a deterministic file/index tiebreaker. It also groups different job IDs connected by an identical source-posting ID when employer, title and role agree; missing/conflicting identity evidence remains separate and flagged. The original pages keep every version and the membership ledger preserves every provider ID. Content/rule fingerprints identify batches; identical reruns append nothing. Changed transformation rules create a retained new batch, and `audit.active_batch` selects the current one. Unique keys and validation apply to processed snapshots, never to acquired raw records. The staging text is already flattened and title/description formatting has been normalized; it is **not** an original JSON archive.

SQL performs numeric/date conversion, null handling, suppression flags, salary validation, role/SOC and geographic joins, and initial aggregations. The four larger clean outputs are persisted as typed, indexed materialized views and rebuilt transactionally from retained staging data. Conservative title classification, source-identity grouping and matching the same skill aliases across both text sources happen in Python. [sql/quality_checks.sql](sql/quality_checks.sql) contains convenient read-only demonstration queries. Run `audit_data.py` to enforce assertions and export results.

MongoDB aggregation also performs canonical ID selection, whitespace normalization, date conversion, nested-location reshaping and Decimal128 salary conversion/flags. Its final `$merge` stages target `clean_job_summaries` and `clean_pay_ranges`; `raw_pages` stays untouched. The two processing paths start from the same files; MongoDB summaries are not claimed as the existing PostgreSQL pipeline's upstream input. **All 19 PostgreSQL checks and 11 MongoDB/cross-store checks pass**, including equality of every salary row/value/eligibility flag. Current source/version filters and credential-free host/database locators are in [reports/data_access.json](reports/data_access.json).

## Cleaning decisions that affect interpretation

- The raw occurrence ledger contains **1,930 repeated job-ID occurrences**. A second identity check consolidates **890 additional provider records** into shared-source ad groups. All **3,705 provider records** remain inspectable; `serving.analysis_jobs` contains **2,815 analysis groups**. **34 records** have conflicting identity evidence across a shared source ID and remain flagged for review. Identical description text alone never causes a merge. No missing-ID occurrences or conflicting versions of the same job ID occurred. Reviewing the classifier's four initial exclusions exposed underscore/punctuation boundaries; corrected rules retain all four, and no current records are excluded by scope.
- Keep `known`, `derived`, `source_omitted`, `source_unmapped` and `extraction_failed` distinct. Missing salary fields and failed extraction do not establish that an employer withheld pay.
- Convert money from **cents to dollars**. Primary comparisons require complete positive ranges, known source-pay status, USD, explicit annual period and bounds between $15,000 and $1,000,000. These bounds are review rules, not claims about true market limits. Hourly/monthly/unknown-period amounts stay available and are excluded from the primary comparison. Multiple distinct ranges are flagged rather than averaged silently.
- Validate Headcount's explicit CBSA code against the pinned BLS metro vintage. Preserve unknown, foreign, nonmetro and unmatched locations; do not guess codes from city names. Differences in metro titles are logged. Single-job previews only assign a metro when every U.S. location supports one identical verified metro.
- Main metro/state association counts and skill frequencies use distinct **source-linked ad groups** within each geography/role and are **not additive across geographies**. Source-posting salary comparisons require an exact normalized city/state match to a verified job-level metro, exclude explicitly remote postings and require one unique annual range per ad group/metro. They remain descriptive comparisons between a 2026 convenience snapshot and May 2025 wages. The one-row-per-provider-job view is retained for reconciliation, alongside the grouped analysis view; neither unit establishes true numbers of funded vacancies.
- O*NET Software Skills examples are matched with the same limited dictionary used for postings. `matched_in_onet_software_examples=false` means no matching alias in that role's selected file, not proof that O*NET omits the concept. Essential Skills ratings are contextual references with suppression/scale labels, not percentages of ads requiring a skill.

## Acquisition and teamwork

The current sample is nontrivial for Milestone 2; another API pull is not required to demonstrate ingestion/initial cleaning. More capped pages would not by themselves make the sample representative. Preserve existing collection directories and their exact resume settings. Any future collection should use a new output folder if states, titles, page size or time scope changes, and should check provider quota/billing first.

`collect_headcount_state_safe.py` is the adopted collector. `collect_headcount_capped.py` is the earlier national-title collector and is not the source of this ten-state snapshot. `scripts/ingest_adzuna.py` and `scripts/transform_postings.py` are retained as archived implementations; direct execution now stops with migration guidance. `config/metro_crosswalk.csv` is a legacy empty Adzuna file; Headcount's explicit metro codes replace that manual mapping step.

Share original source folders using the team's existing storage. `data/` and `.env` are ignored by Git. Keep `reports/raw_file_manifest.json` with the backup to verify file integrity. [MongoDB access handoff](docs/MONGODB_HANDOFF.md)
