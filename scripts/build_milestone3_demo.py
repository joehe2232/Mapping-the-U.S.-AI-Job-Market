"""Execute the Milestone 3 notebook from saved results and export HTML."""
import json
import sys
from copy import deepcopy
from pathlib import Path
from textwrap import dedent

import nbformat as nbf
from nbclient import NotebookClient
from nbconvert import HTMLExporter
from pipeline_common import ROOT


def build():
    cells = []

    def section(contents):
        cells.append(nbf.v4.new_markdown_cell(dedent(contents).strip()))

    def code(contents):
        cells.append(nbf.v4.new_code_cell(dedent(contents).strip()))

    section("""
    # Mapping the U.S. AI Job Market
    **95-815 · SecB2 Group 07 · Milestone 3 serving and analysis demo**

    Follow the November 2026 Headcount snapshot from source pages to four research questions. The default uses the checked-in CSVs and figures and needs no database connection. Set **LIVE = True** in the first cell to read the published PostgreSQL release, recompute the experiments and check the MongoDB collection guide.

    [Team retrieval guide](../docs/MILESTONE3_SERVING_GUIDE.md) · [Milestone 2 cleaning demo](Milestone2_Data_Walkthrough.ipynb)
    """)
    code("""
    LIVE = False

    import io
    import json
    import sys
    from pathlib import Path
    import pandas as pd
    from IPython.display import Image, display

    root = next(p for p in [Path.cwd(), *Path.cwd().parents]
                if (p/'reports/milestone3/analysis_run.json').is_file())
    folder = root/'reports/milestone3'
    run = json.loads((folder/'analysis_run.json').read_text(encoding='utf-8'))
    publication = json.loads((folder/'serving_quality.json').read_text(encoding='utf-8'))
    if LIVE:
        sys.path.insert(0, str(root/'scripts'))
        from analyze_market import load_release, analyze, verify_results
        from plot_market_analysis import FIGURES
        import matplotlib.pyplot as plt
        facts, catalog = load_release()
        results = analyze(facts)
        checks = verify_results(facts, results)
        release = facts['release'].iloc[0].to_dict()
    else:
        catalog = pd.read_csv(folder/'dataset_catalog.csv')
        results = {p.stem:pd.read_csv(p, dtype={'metro_code':str,'bls_soc':str,'onet_soc':str})
                   for p in folder.glob('*.csv') if p.stem != 'dataset_catalog'}
        checks, release = run['checks'], run['release']

    def figure(name, alt):
        if LIVE:
            plot = FIGURES[name](results)
            image = io.BytesIO()
            plot.savefig(image, format='png', dpi=135)
            plt.close(plot)
            display(Image(data=image.getvalue(), alt=alt, width=950))
        else:
            display(Image(filename=folder/'figures'/f'{name}.png', alt=alt, width=950))

    display(pd.DataFrame([release])[['batch_id','headcount_pages','headcount_occurrences',
                                    'headcount_provider_ids','bls_release','onet_release']])
    """)
    section("""
    ## From collection to serving

    Headcount supplies the nested ads. The collector saved response pages, query metadata and checksums. The government sources supply BLS employment and wage estimates and O*NET occupation and software references. MongoDB keeps the original Headcount JSON and processes field states, dates and pay amounts. PostgreSQL holds raw government cells, flattened Headcount evidence, typed relations and the integrated analysis release.

    In PostgreSQL, start with **analytics.dataset_catalog**. In MongoDB Atlas or Compass, start with **ai_job_market.dataset_catalog**, which lists collections and version filters. The team guide provides both connection locations.

    **Recording sequence.** Open MongoDB's raw_pages with the snapshot filter and expand one payload.response.data item. Find a corresponding job in clean_job_summaries or clean_pay_ranges. In PostgreSQL, open the catalog, then show ad and ad_metro_pay. Continue to a chart below. The Milestone 2 notebook has detailed raw-to-clean examples.
    """)
    code("""
    mongo_rows = publication.get('mongodb', {}).get('collections', [])
    if LIVE:
        from ingest_headcount_mongo import mongo_database
        from pymongo.errors import PyMongoError
        try:
            client, database = mongo_database()
            try:
                mongo_rows = list(database.dataset_catalog.find().sort('_id',1))
            finally:
                client.close()
        except (KeyError, PyMongoError):
            print('MongoDB live preview unavailable. Showing the saved collection guide.')
    if mongo_rows:
        display(pd.DataFrame(mongo_rows)[['_id','row_grain','document_count','purpose']]
                .rename(columns={'_id':'MongoDB collection'}))
    display(catalog[['relation_name','row_grain','primary_key_columns','row_count','useful_for']])
    """)
    section("""
    ### How the join works

    **ad_id** identifies a source-linked ad group. Counts at the provider-job, location, salary-range and ad-group levels answer different questions. Join by the documented keys to avoid multiplying results. The salary facts already carry a BLS comparison. To inspect the live rows in pgAdmin, paste the SQL printed below.
    """)
    code("""
    query = '''
    SELECT a.title, a.role, p.metro_name, p.occupation_mapping,
           p.advertised_min_usd, p.advertised_max_usd, p.bls_annual_median_usd,
           round(p.midpoint_gap_pct, 1) AS midpoint_gap_pct
    FROM analytics.ad_metro_pay p
    JOIN analytics.ad a USING (batch_id, ad_id)
    WHERE p.has_sampled_state_location
    ORDER BY p.ad_id, p.metro_code LIMIT 5;
    '''
    print(query.strip())
    if LIVE:
        from sqlalchemy import text
        from pipeline_common import database_engine
        engine = database_engine()
        with engine.connect() as connection:
            connection.execute(text('SET TRANSACTION READ ONLY'))
            display(pd.read_sql_query(text(query), connection))
        engine.dispose()
    else:
        display(results['q2_pay_by_role'][['role','comparison_rows','distinct_ads','all_sample_ads']])
    """)
    section("""
    ## Q1 · Which metros show the most ads in the sample?

    **Why and expectation.** Job seekers need a starting point for where to look. Large metros may lead on volume. Employer concentration and small employment denominators can change the relative positions.

    **How.** Count distinct ad groups within each verified metro with a location in one of the ten queried states. Recount after excluding groups with explicit remote evidence and after removing the leading named representative employer within each metro. These are separate sensitivity checks. An ad with two metros contributes to both.

    Count ads by metro and BLS SOC before attaching the OEWS employment denominator. Three title groups share SOC 15-2051. The ratio is 1,000 × sample ad groups / BLS employment. Display ratios with positive reported employment and at least 15 ad groups. BLS counts cover the whole metro, which can extend beyond the queried states.
    """)
    code("""
    metros = results['q1_metro_counts']
    display(metros[['metro_name','ad_groups','without_explicit_remote','leading_employer',
                    'after_removing_leading_employer','rank_without_leading_employer']].head(10))
    figure('01_metro_volume','Metro sample counts with remote and employer sensitivity')
    figure('02_metro_employment_context','Sample ad-group counts per 1,000 BLS workers')
    top = metros.iloc[0]
    swing = (metros.head(10).assign(rank_change=lambda x:x.rank_without_leading_employer-x.baseline_rank)
             .sort_values('rank_change',ascending=False).iloc[0])
    intensity = results['q1_metro_soc_intensity'].query("bls_soc == '15-2051' and meets_display_floor")
    display(intensity[['metro_name','ad_groups','bls_employment','ad_groups_per_1000_workers']].head(5).round(1))
    print(f"{top.metro_name} leads this sample with {top.ad_groups:,} metro links.")
    print(f"{swing.metro_name} moves from rank {swing.baseline_rank} to {swing.rank_without_leading_employer} "
          f"when its leading named employer is removed.")
    """)
    section("""
    ## Q2 · How do advertised ranges compare with matched BLS wages?

    **Why and expectation.** Candidates and employers can use a local benchmark when interpreting a posted range. We expect variation by role and market because the ads and BLS estimates represent different populations and vintages. Several roles use proxy occupations.

    **How.** Start with one comparable annual USD range per ad–metro. Match a listed source to the metro by city/state, exclude explicit remote evidence, and retain one distinct eligible range with a positive matched BLS median. Require an ad location within a queried state in that metro. The supporting salary listing can be in another part of a cross-state metro. Compute 100 × (advertised midpoint / BLS median − 1) for each row. Report medians, 25th–75th percentile spread, and whether the entire range is above, below or includes the benchmark.

    **Sensitivity.** Take each ad's median gap across its metros, then compare role medians before and after removing the largest named employer by eligible ad count. A third variant excludes groups with unresolved source identity. Use at least 20 distinct ads for the metro-by-role comparison shortlist.
    """)
    code("""
    pay = results['q2_pay_by_role']
    display(pay[['role','occupation_mapping','distinct_ads','comparison_rows','comparison_coverage_pct',
                 'median_gap_pct','entirely_above','includes_bls_median','entirely_below']].round(1))
    figure('03_pay_benchmarks','Median and interquartile spread of advertised pay gaps')
    figure('04_pay_sensitivity','Comparison of ad–metro and per-ad pay gap summaries')
    cells = results['q2_pay_by_metro_role'].query('meets_display_floor').sort_values('median_gap_pct')
    widest = pd.concat([cells.head(4),cells.tail(4)]).drop_duplicates(['metro_code','role'])
    display(widest[['metro_name','role','occupation_mapping','distinct_ads','median_gap_pct']].round(1))
    display(results['q2_pay_sensitivity'].pivot(index='role',columns='variant',values='median_gap_pct').round(1))
    direct = pay.loc[pay.occupation_mapping.eq('direct')].iloc[0]
    print(f"The direct {direct.role} comparison covers {direct.distinct_ads:,} groups "
          f"across {direct.comparison_rows:,} metro rows. Its median midpoint gap is {direct.median_gap_pct:+.1f}%.")
    """)
    section("""
    ## Q3 · What skills do the ads mention, and what matches O*NET?

    **Why and expectation.** Students and educators can look for common skill combinations and compare industry wording with the occupational reference. We expect foundational software terms to match reference examples more often than recent AI terminology.

    **How.** Count a dictionary phrase once per ad group across member titles and descriptions. Divide by the role total and repeat using only groups with known descriptions. Apply the same aliases to O*NET software examples for the mapped occupation. To find bundles, compare the number of ads mentioning both skills with the number mentioning either skill, a measure called Jaccard similarity. Keep pairs with at least 20 joint mentions.

    **Interpretation.** Mentions can describe requirements, preferences or job duties. A missing alias can reflect the selected file, its wording or the SOC mapping.
    """)
    code("""
    figure('05_skill_mentions','Role-specific skill mention rates and O*NET software example matches')
    skills = results['q3_skill_mentions']
    emerging = skills.loc[skills.skill.isin(['llm','generative ai','mlops'])].sort_values('mention_pct',ascending=False)
    display(emerging[['role','skill','ads_mentioning','ads_in_role','mention_pct',
                      'mention_pct_described_ads','onet_matching_examples']].head(10).round(1))
    display(results['q3_skill_pairs'].groupby('role',sort=False).head(1).reset_index(drop=True).round(3))
    """)
    section("""
    ## Q4 · How much salary evidence does the source provide by state and role?

    **Why and expectation.** A headline disclosure percentage can hide unequal source coverage. States can have different role mixes, and some ads have no listed source posting with that state attached.

    **How.** At one ad–state link per state, track salary observed, explicitly omitted, unresolved despite a matched local listing, or without matched local listed evidence. Positive nonannual amounts can count as observed. Keep both unknown categories in the denominator. The all-unknown-present scenario gives the share if every unknown link had pay.

    For standardization, retain roles with at least 10 links in every sampled state. Apply the same pooled role weights to each state. Compare crude and standardized shares on the same common roles. Other differences in employer mix, source and collection practices remain relevant.
    """)
    code("""
    states = results['q4_state_coverage']
    figure('06_state_salary_evidence','Salary evidence by state and the common-role comparison')
    display(states[['state_code','ad_state_links','salary_observed','source_omitted','unresolved_source_pay',
                    'no_local_listed_source','observed_pct','pct_if_all_unknown_have_salary',
                    'common_role_crude_pct','standardized_observed_pct']].round(1))
    display(results['q4_standardization_weights'].round(3))
    roles = results['q4_state_role_coverage'].query('meets_role_floor')
    display(roles.pivot(index='state_code',columns='role',values='observed_pct').round(1))
    first, last = states.iloc[0], states.iloc[-1]
    print(f"Observed salary fields range from {last.observed_pct:.1f}% in {last.state_code} "
          f"(n={last.ad_state_links}) to {first.observed_pct:.1f}% in {first.state_code} (n={first.ad_state_links}).")
    """)
    section("""
    ## Use the findings

    The comparisons use a title-capped snapshot from ten queried states. The cohort can help job seekers compare local offers and educators identify skill bundles. Count and ratio estimates describe the collected ads. The pay gaps combine advertised ranges and employment wages from different vintages and populations. Salary coverage also reflects what the provider and the pipeline could observe. These are descriptive experiments with their denominators and missing evidence shown.

    **For the report or recording.** Choose the employer sensitivity, direct data scientist benchmark, skills heatmap or salary evidence breakdown. Each has a corresponding CSV in **reports/milestone3/** and a PNG/SVG in **reports/milestone3/figures/**.

    **Reproduce.** From the repository root, run **scripts/build_analytics.py**, **scripts/analyze_market.py**, then **scripts/build_milestone3_demo.py** with your environment's Python. The README gives the exact commands and prior ingestion steps. Analysis functions are in **scripts/analyze_market.py** and serving transforms are in **sql/build_analytics.sql**.
    """)
    code("""
    stored = publication['postgresql']
    displayed_checks = {**stored['checks'], **checks} if stored['batch_id'] == release['batch_id'] else checks
    assert all(displayed_checks.values())
    display(pd.DataFrame(displayed_checks.items(),columns=['Verification','Passed']))
    """)

    notebook = nbf.v4.new_notebook(cells=cells, metadata={
        'kernelspec': {'display_name':'Python (.venv)','language':'python','name':'python3'},
    })
    kernel = Path(sys.prefix)/'share/jupyter/kernels/ai_jobs_m3'
    kernel.mkdir(parents=True,exist_ok=True)
    (kernel/'kernel.json').write_text(json.dumps({
        'argv':[sys.executable,'-m','ipykernel_launcher','-f','{connection_file}'],
        'display_name':'AI Jobs Milestone 3 (.venv)','language':'python',
    }),encoding='utf-8')
    NotebookClient(notebook, timeout=180, kernel_name='ai_jobs_m3',
                   resources={'metadata':{'path':str(ROOT)}}, store_widget_state=False).execute()
    nbf.validate(notebook)
    nbf.write(notebook,ROOT/'notebooks/Milestone3_Serving_and_Analysis.ipynb')
    browser_notebook = deepcopy(notebook)
    browser_notebook.cells[0].source = browser_notebook.cells[0].source.replace(
        '../docs/MILESTONE3_SERVING_GUIDE.md','../../docs/MILESTONE3_SERVING_GUIDE.md').replace(
        '(Milestone2_Data_Walkthrough.ipynb)','(../Milestone2_Data_Walkthrough.html)')
    html, _ = HTMLExporter(template_name='lab').from_notebook_node(browser_notebook)
    (ROOT/'reports/milestone3/Milestone3_Serving_and_Analysis.html').write_text(html, encoding='utf-8')
    print('Saved executed Milestone 3 notebook and HTML.')


if __name__ == '__main__':
    build()
