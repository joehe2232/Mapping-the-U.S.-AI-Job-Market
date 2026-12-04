"""Read the published analytics release and calculate descriptive experiments."""
from itertools import combinations

import numpy as np
import pandas as pd
from sqlalchemy import text

from build_analytics import TABLES
from pipeline_common import ROOT, database_engine, write_json

OUT = ROOT / 'reports/milestone3'
MIN_METRO_SOC = 15
MIN_PAY_CELL = 20
MIN_STATE_ROLE = 10
MIN_SKILL_PAIR = 20
SALARY_STATES = ['salary_observed', 'source_omitted', 'unresolved_source_pay', 'no_local_listed_source']


def load_release():
    engine = database_engine()
    with engine.connect().execution_options(isolation_level='REPEATABLE READ') as conn:
        conn.execute(text('SET TRANSACTION READ ONLY'))
        release = pd.read_sql_query(text('SELECT * FROM analytics.release'), conn)
        if len(release) != 1:
            raise ValueError('Expected one published analytics release.')
        batch = release.at[0,'batch_id']
        can_check_active = conn.execute(text("""SELECT has_schema_privilege(n.oid,'USAGE')
            AND has_table_privilege(c.oid,'SELECT') FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='audit' AND c.relname='active_batch'""")).scalar()
        if can_check_active and conn.execute(text('SELECT batch_id FROM audit.active_batch')).scalar_one() != batch:
            raise ValueError('Serving release and active clean batch differ. Run build_analytics.py.')
        catalog = pd.read_sql_query(text('SELECT * FROM analytics.dataset_catalog ORDER BY relation_name'), conn)
        expected = dict(zip(catalog.relation_name, catalog.row_count))
        frames = {}
        for name in TABLES:
            frame = pd.read_sql_query(text(f'SELECT * FROM analytics.{name}'), conn)
            if len(frame) != expected['analytics.'+name] or set(frame.batch_id) != {batch}:
                raise ValueError(f'Serving rows do not reconcile to catalog and release: {name}')
            frames[name] = frame
    engine.dispose()
    return frames, catalog


def geography(data):
    metro = data['ad_metro']
    footprint = metro.loc[metro.has_sampled_state_location].copy()
    footprint['without_explicit_remote'] = ~footprint.has_explicit_remote_member
    employers = (footprint.dropna(subset=['employer'])
                 .groupby(['metro_code','employer']).size().rename('employer_ads').reset_index()
                 .sort_values(['metro_code','employer_ads','employer'], ascending=[True,False,True]))
    leading = employers.drop_duplicates('metro_code').rename(columns={'employer':'leading_employer'})
    counts = (footprint.groupby(['metro_code','metro_name'], as_index=False)
              .agg(ad_groups=('ad_id','nunique'), without_explicit_remote=('without_explicit_remote','sum'),
                   known_employer_ads=('employer','count')))
    counts = counts.merge(leading,on='metro_code',how='left',validate='one_to_one')
    counts['after_removing_leading_employer'] = counts.ad_groups - counts.employer_ads.fillna(0).astype(int)
    counts['leading_employer_pct_of_known'] = 100 * counts.employer_ads / counts.known_employer_ads
    counts['all_geography_ad_groups'] = counts.metro_code.map(metro.groupby('metro_code').ad_id.nunique())
    counts['baseline_rank'] = counts.ad_groups.rank(method='min', ascending=False).astype(int)
    counts['rank_without_leading_employer'] = counts.after_removing_leading_employer.rank(method='min', ascending=False).astype(int)

    # Roll up by BLS occupation before attaching employment because three roles share one SOC.
    soc = (footprint.groupby(['metro_code','metro_name','bls_soc'], as_index=False)
           .agg(ad_groups=('ad_id','nunique'), without_explicit_remote=('without_explicit_remote','sum')))
    soc = soc.merge(data['metro_soc'].drop(columns=['batch_id','metro_name']),
                    on=['metro_code','bls_soc'],how='left',validate='one_to_one')
    soc['ad_groups_per_1000_workers'] = 1000 * soc.ad_groups / soc.bls_employment.where(soc.bls_employment.gt(0))
    soc['without_explicit_remote_per_1000'] = (
        1000 * soc.without_explicit_remote / soc.bls_employment.where(soc.bls_employment.gt(0)))
    soc['meets_display_floor'] = soc.ad_groups.ge(MIN_METRO_SOC) & soc.bls_employment.gt(0)
    return (counts.sort_values(['ad_groups','metro_code'],ascending=[False,True]),
            soc.sort_values(['bls_soc','ad_groups_per_1000_workers','metro_code'],ascending=[True,False,True]))


def summarize_pay(rows, keys):
    result = (rows.groupby(keys,as_index=False)
              .agg(comparison_rows=('ad_id','size'), distinct_ads=('ad_id','nunique'),
                   median_gap_usd=('midpoint_gap_usd','median'), median_gap_pct=('midpoint_gap_pct','median'),
                   gap_pct_p25=('midpoint_gap_pct',lambda x:x.quantile(.25)),
                   gap_pct_p75=('midpoint_gap_pct',lambda x:x.quantile(.75)),
                   median_advertised_midpoint_usd=('advertised_midpoint_usd','median'),
                   median_matched_bls_usd=('bls_annual_median_usd','median'),
                   entirely_above=('range_vs_bls',lambda x:x.eq('entirely_above').sum()),
                   includes_bls_median=('range_vs_bls',lambda x:x.eq('includes_bls_median').sum()),
                   entirely_below=('range_vs_bls',lambda x:x.eq('entirely_below').sum())))
    result['meets_display_floor'] = result.distinct_ads.ge(MIN_PAY_CELL)
    return result


def salary_benchmarks(data):
    comparable = data['ad_metro_pay']
    rows = comparable.loc[comparable.has_sampled_state_location].copy()
    role_pay = summarize_pay(rows,['role','occupation_mapping'])
    universe = data['ad'].groupby('role').ad_id.nunique()
    role_pay['all_sample_ads'] = role_pay.role.map(universe)
    role_pay['comparison_coverage_pct'] = 100 * role_pay.distinct_ads / role_pay.all_sample_ads
    sensitivity = []
    for role, group in rows.groupby('role'):
        known_employers = group.dropna(subset=['employer']).groupby('employer').ad_id.nunique()
        leader = sorted(known_employers.index, key=lambda name:(-known_employers[name],name))[0] if len(known_employers) else None
        for label, subset in [('One vote per ad', group), ('One vote per ad, leading employer removed',
            group.loc[group.employer.ne(leader)] if leader else group),
            ('One vote per ad, unresolved identity excluded', group.loc[~group.identity_review])]:
            within_ad = subset.groupby('ad_id').midpoint_gap_pct.median()
            sensitivity.append({'role':role,'variant':label,'distinct_ads':len(within_ad),
                                'leading_employer':leader,'median_gap_pct':within_ad.median()})
    return (role_pay, summarize_pay(rows,['metro_code','metro_name','role','occupation_mapping']),
            pd.DataFrame(sensitivity))


def skill_mentions(data):
    ads = data['ad'][['ad_id','role','has_known_description']]
    with_role = data['ad_skill'].merge(ads,on='ad_id',validate='many_to_one')
    denominators = ads.groupby('role',as_index=False).agg(
        ads_in_role=('ad_id','size'), ads_with_known_description=('has_known_description','sum'))
    mentions = with_role.groupby(['role','skill'],as_index=False).agg(
        ads_mentioning=('ad_id','size'), described_ads_mentioning=('has_known_description','sum'))
    grid = (data['role_skill_reference'].drop(columns='batch_id')
            .merge(denominators,on='role',validate='many_to_one')
            .merge(mentions,on=['role','skill'],how='left',validate='one_to_one'))
    for name in ['ads_mentioning','described_ads_mentioning']:
        grid[name] = grid[name].fillna(0).astype(int)
    grid['mention_pct'] = 100 * grid.ads_mentioning / grid.ads_in_role
    grid['mention_pct_described_ads'] = (
        100 * grid.described_ads_mentioning / grid.ads_with_known_description.replace(0,np.nan))
    grid['onet_alias_match'] = grid.onet_matching_examples.gt(0)
    pairs = []
    for role, group in with_role.groupby('role'):
        sets = {skill:set(rows.ad_id) for skill,rows in group.groupby('skill')}
        for left,right in combinations(sorted(sets),2):
            shared = len(sets[left] & sets[right])
            if shared >= MIN_SKILL_PAIR:
                pairs.append({'role':role,'skill_a':left,'skill_b':right,'ads_with_both':shared,
                              'ads_with_either':len(sets[left] | sets[right]),
                              'jaccard_similarity':shared / len(sets[left] | sets[right])})
    bundles = pd.DataFrame(pairs, columns=['role','skill_a','skill_b','ads_with_both','ads_with_either','jaccard_similarity'])
    return (grid.sort_values(['role','ads_mentioning','skill'],ascending=[True,False,True]),
            bundles.sort_values(['role','jaccard_similarity','ads_with_both','skill_a','skill_b'],
                                ascending=[True,False,False,True,True]))


def add_coverage_metrics(counts):
    for state in SALARY_STATES:
        if state not in counts:
            counts[state] = 0
    counts['ad_state_links'] = counts[SALARY_STATES].sum(axis=1)
    counts['observed_pct'] = 100 * counts.salary_observed / counts.ad_state_links
    unknown = counts.unresolved_source_pay + counts.no_local_listed_source
    counts['pct_if_all_unknown_have_salary'] = 100 * (counts.salary_observed + unknown) / counts.ad_state_links
    return counts


def state_salary_coverage(data):
    rows = data['ad_state_salary']
    grouped = (rows.groupby(['state_code','role','salary_evidence']).size()
               .unstack(fill_value=0).reset_index().rename_axis(None,axis=1))
    detailed = add_coverage_metrics(grouped)
    detailed['meets_role_floor'] = detailed.ad_state_links.ge(MIN_STATE_ROLE)
    totals = add_coverage_metrics(detailed.groupby('state_code',as_index=False)[SALARY_STATES].sum())

    # Only compare roles that have at least the display floor in every state.
    support = detailed.pivot(index='state_code',columns='role',values='ad_state_links').fillna(0)
    common = support.columns[support.ge(MIN_STATE_ROLE).all()].tolist()
    common_rows = detailed.loc[detailed.role.isin(common)].copy()
    weights = common_rows.groupby('role').ad_state_links.sum().rename('pooled_associations').reset_index()
    weights['pooled_role_weight'] = weights.pooled_associations / weights.pooled_associations.sum()
    common_rows = common_rows.merge(weights,on='role',validate='many_to_one')
    common_rows['weighted_observed'] = common_rows.observed_pct * common_rows.pooled_role_weight
    common_rows['weighted_unknown_upper'] = (
        common_rows.pct_if_all_unknown_have_salary * common_rows.pooled_role_weight)
    adjusted = common_rows.groupby('state_code',as_index=False).agg(
        common_role_links=('ad_state_links','sum'), common_role_observed=('salary_observed','sum'),
        standardized_observed_pct=('weighted_observed','sum'),
        standardized_pct_if_all_unknown_have_salary=('weighted_unknown_upper','sum'))
    adjusted['common_role_crude_pct'] = 100 * adjusted.common_role_observed / adjusted.common_role_links
    totals = totals.merge(adjusted,on='state_code',how='left',validate='one_to_one')
    return totals.sort_values('observed_pct',ascending=False), detailed, weights


def analyze(data):
    metros, metro_soc = geography(data)
    pay_roles, pay_metros, pay_sensitivity = salary_benchmarks(data)
    skills, bundles = skill_mentions(data)
    state_totals, state_roles, weights = state_salary_coverage(data)
    employer = (data['ad'].groupby('employer',dropna=False,as_index=False)
                .agg(ad_groups=('ad_id','size'), provider_records=('provider_job_count','sum'))
                .sort_values(['ad_groups','employer'],ascending=[False,True],na_position='last'))
    employer['ad_group_share_pct'] = 100 * employer.ad_groups / len(data['ad'])
    return {
        'q1_metro_counts':metros, 'q1_metro_soc_intensity':metro_soc,
        'q2_pay_by_role':pay_roles, 'q2_pay_by_metro_role':pay_metros, 'q2_pay_sensitivity':pay_sensitivity,
        'q3_skill_mentions':skills, 'q3_skill_pairs':bundles,
        'q4_state_coverage':state_totals, 'q4_state_role_coverage':state_roles, 'q4_standardization_weights':weights,
        'sample_employer_concentration':employer,
    }


def verify_results(data, results):
    pay = results['q2_pay_by_role']
    metro = results['q1_metro_counts']
    state = results['q4_state_coverage']
    skills = results['q3_skill_mentions']
    weights = results['q4_standardization_weights']
    checks = {
        'metro_counts_equal_sampled_state_links':int(metro.ad_groups.sum()) == int(data['ad_metro'].has_sampled_state_location.sum()),
        'pay_coverage_counts_reconcile':int(pay.comparison_rows.sum()) == int(data['ad_metro_pay'].has_sampled_state_location.sum()),
        'pay_range_categories_partition_comparisons':bool(pay[['entirely_above','includes_bls_median','entirely_below']].sum(axis=1).eq(pay.comparison_rows).all()),
        'skill_mentions_reconcile':int(skills.ads_mentioning.sum()) == len(data['ad_skill']),
        'skill_denominators_bound_mentions':bool(skills.ads_mentioning.le(skills.ads_in_role).all()),
        'state_evidence_partitions_scope':int(state.ad_state_links.sum()) == len(data['ad_state_salary']),
        'common_role_weights_normalized':bool(len(weights) == 0 or np.isclose(weights.pooled_role_weight.sum(),1)),
        'observed_share_and_unknown_scenario_ordered':bool(state.pct_if_all_unknown_have_salary.between(0,100).all()
            and state.observed_pct.le(state.pct_if_all_unknown_have_salary).all()),
    }
    failed = [name for name, passed in checks.items() if not passed]
    if failed:
        raise ValueError('Analysis checks failed: ' + ', '.join(failed))
    return checks


def run():
    from plot_market_analysis import save_figures

    data, catalog = load_release()
    results = analyze(data)
    checks = verify_results(data, results)
    OUT.mkdir(parents=True,exist_ok=True)
    catalog.to_csv(OUT/'dataset_catalog.csv',index=False)
    for name, frame in results.items():
        frame.to_csv(OUT/(name+'.csv'),index=False)
    release = data['release'].iloc[0].to_dict()
    write_json(OUT/'analysis_run.json', {
        'release': release, 'checks': checks,
        'display_floors': {'metro_soc_ads':MIN_METRO_SOC,'pay_cell_ads':MIN_PAY_CELL,
                           'state_role_ads':MIN_STATE_ROLE,'skill_pair_ads':MIN_SKILL_PAIR},
        'analysis_counts': {
            'ad_groups':len(data['ad']), 'all_metro_links':len(data['ad_metro']),
            'sampled_state_metro_links':int(data['ad_metro'].has_sampled_state_location.sum()),
            'all_salary_comparisons':len(data['ad_metro_pay']),
            'sampled_state_salary_comparisons':int(data['ad_metro_pay'].has_sampled_state_location.sum()),
            'sampled_state_ads_in_salary_comparisons':data['ad_metro_pay'].loc[
                data['ad_metro_pay'].has_sampled_state_location,'ad_id'].nunique(),
            'ad_state_links':len(data['ad_state_salary']),
        },
    })
    save_figures(results, OUT/'figures')
    print('Exported',len(results),'analysis tables and passed',len(checks),'reconciliation checks.')


if __name__ == '__main__':
    run()
