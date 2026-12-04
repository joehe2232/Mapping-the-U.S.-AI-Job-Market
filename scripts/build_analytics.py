"""Publish the Milestone 3 PostgreSQL serving release and MongoDB collection guide."""
import argparse
import json

from psycopg import sql

from ingest_headcount_mongo import mongo_database
from pipeline_common import ROOT, database_engine, write_json
from posting_rules import SKILLS


# name: (primary key after batch_id, row grain, purpose, caution)
TABLES = {
    'release': ((), 'One active published release',
        'Headcount batch, acquisition counts, BLS and O*NET releases, and refresh time.',
        'Rebuild after activating a new clean batch.'),
    'ad': (('ad_id',), 'One source-linked ad group',
        'Role and SOC labels, representative job and employer, member counts and evidence flags.',
        'Representative fields describe one member. Child tables carry evidence across members.'),
    'ad_metro': (('ad_id', 'metro_code'), 'One ad group × verified metro',
        'Metro links, sampled-state evidence, and provider job counts before cross-ID grouping.',
        'An ad may appear in several metros. Remote is an evidence flag.'),
    'metro_soc': (('metro_code', 'bls_soc'), 'One observed metro × mapped BLS SOC',
        'Official employment and median USD wages with release and suppression metadata.',
        'Use this key for denominators. Several project roles can share the same BLS SOC.'),
    'ad_metro_pay': (('ad_id', 'metro_code'), 'One comparable ad group × metro',
        'Annual USD range, midpoint, BLS median, dollar and percent differences, and overlap classification.',
        'Uses one distinct eligible range per metro after excluding explicit remote evidence.'),
    'ad_skill': (('ad_id', 'skill'), 'One ad group × dictionary skill mentioned',
        'Distinct title or description mentions across all provider records in an ad group.',
        'Mentions do not measure proficiency or whether the skill is required.'),
    'role_skill_reference': (('role', 'skill'), 'One target role × dictionary skill',
        'Full dictionary grid and distinct matching O*NET software examples by mapped occupation.',
        'Zero means no alias match in the selected software file for the mapped occupation.'),
    'ad_state_salary': (('ad_id', 'state_code'), 'One ad group × sampled state',
        'Source salary observed, omitted, unresolved, or without matched local listed evidence.',
        'State can overlap across ads. Extraction coverage is distinct from legal disclosure.'),
}


def publish_postgres():
    engine = database_engine()
    with engine.begin() as connection:
        cursor = connection.connection.driver_connection.cursor()
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext('ai_jobs_headcount_ingest'))")
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext('ai_jobs_reference_ingest'))")
        cursor.execute("CREATE TEMP TABLE m3_skill_dictionary (skill text PRIMARY KEY) ON COMMIT DROP")
        cursor.executemany("INSERT INTO m3_skill_dictionary VALUES (%s)", [(s,) for s in SKILLS])
        cursor.execute((ROOT/'sql/build_analytics.sql').read_text(encoding='utf-8'))
        print('Prepared serving tables. Checking counts and keys.', flush=True)
        checks = {
            'one_active_release': 'SELECT count(*) = 1 FROM m3_release',
            'ad_groups_match_membership': 'SELECT count(*) = (SELECT count(DISTINCT entity_id) FROM clean.job_entities) AND count(*) > 0 FROM m3_ad',
            'all_provider_members_preserved': 'SELECT sum(provider_job_count) = (SELECT count(*) FROM clean.postings) FROM m3_ad',
            'pay_ranges_valid': """SELECT count(*) > 0 AND bool_and(
                advertised_min_usd >= 15000 AND advertised_min_usd <= advertised_midpoint_usd
                AND advertised_midpoint_usd <= advertised_max_usd AND advertised_max_usd <= 1000000
                AND bls_annual_median_usd > 0) FROM m3_ad_metro_pay""",
            'pay_has_correct_metro_and_ad_parent': """SELECT NOT EXISTS(
                SELECT 1 FROM m3_ad_metro_pay p LEFT JOIN m3_ad_metro m USING (batch_id, ad_id, metro_code)
                WHERE m.ad_id IS NULL OR m.bls_soc <> p.bls_soc)""",
            'location_associations_and_bls_keys_align': """SELECT NOT EXISTS(
                SELECT 1 FROM m3_ad_metro a LEFT JOIN m3_metro_soc b USING (batch_id, metro_code, bls_soc)
                WHERE b.bls_soc IS NULL OR a.provider_jobs_at_metro < 1)""",
            'source_salary_categories_valid': """SELECT count(*) > 0 AND bool_and(
                salary_evidence IN ('salary_observed','source_omitted','unresolved_source_pay','no_local_listed_source')
                AND (matched_member_listing_links = 0) = (salary_evidence = 'no_local_listed_source'))
                FROM m3_ad_state_salary""",
            'reference_grid_all_roles_and_skills': """SELECT count(*) = (SELECT count(*) FROM clean.role_mappings)
                * (SELECT count(*) FROM m3_skill_dictionary) FROM m3_role_skill_reference""",
            'all_mentions_have_reference_grid_keys': """SELECT NOT EXISTS(
                SELECT 1 FROM m3_ad_skill s JOIN m3_ad a USING(batch_id, ad_id)
                LEFT JOIN m3_role_skill_reference r USING(batch_id,role,skill) WHERE r.skill IS NULL)""",
        }
        results = {}
        for name, query in checks.items():
            cursor.execute(query)
            results[name] = cursor.fetchone()[0] is True
        cursor.execute("SELECT batch_id FROM m3_release")
        batch_id = cursor.fetchone()[0]
        previous = json.loads((ROOT/'reports/data_quality.json').read_text(encoding='utf-8'))
        if previous['batch']['batch_id'] == batch_id:
            baseline = next(row['rows'] for row in previous['results']['table_counts']
                            if row['table_name'] == 'serving.salary_comparisons')
            cursor.execute('SELECT count(*) FROM m3_ad_metro_pay')
            results['pay_count_matches_milestone_2'] = cursor.fetchone()[0] == baseline
        failed = [name for name, passed in results.items() if not passed]
        if failed:
            raise ValueError('Serving checks failed: ' + ', '.join(failed))

        cursor.execute("CREATE SCHEMA IF NOT EXISTS analytics")
        cursor.execute("COMMENT ON SCHEMA analytics IS 'Milestone 3 serving dataset. Start with dataset_catalog and release.'")
        cursor.execute("""CREATE TABLE IF NOT EXISTS analytics.dataset_catalog (
            relation_name text PRIMARY KEY, row_grain text NOT NULL, primary_key_columns text NOT NULL,
            row_count bigint NOT NULL, useful_for text NOT NULL, interpretation text NOT NULL)""")
        cursor.execute("COMMENT ON TABLE analytics.dataset_catalog IS 'Start here. Each row explains one analysis table.'")
        cursor.execute("DELETE FROM analytics.dataset_catalog")
        counts = {}
        for name, (key, grain, purpose, caution) in TABLES.items():
            target = sql.Identifier('analytics', name)
            source = sql.Identifier('m3_' + name)
            columns = ('batch_id', *key)
            primary_key = sql.SQL(', ').join(map(sql.Identifier, columns))
            cursor.execute(sql.SQL('CREATE TABLE IF NOT EXISTS {} (LIKE {}, PRIMARY KEY ({}))')
                           .format(target, source, primary_key))
            cursor.execute(sql.SQL('DELETE FROM {}').format(target))
            cursor.execute(sql.SQL('INSERT INTO {} SELECT * FROM {}').format(target, source))
            counts[name] = cursor.rowcount
            cursor.execute(sql.SQL('COMMENT ON TABLE {} IS {}').format(target, sql.Literal(grain + '. ' + purpose)))
            cursor.execute(sql.SQL('ANALYZE {}').format(target))
            cursor.execute('INSERT INTO analytics.dataset_catalog VALUES (%s,%s,%s,%s,%s,%s)',
                           ('analytics.'+name, grain, ', '.join(columns), counts[name], purpose, caution))
        # Continue existing named team read access for the new serving schema.
        cursor.execute("""SELECT DISTINCT r.rolname
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            CROSS JOIN LATERAL aclexplode(c.relacl) g
            JOIN pg_roles r ON r.oid=g.grantee
            WHERE n.nspname='serving' AND c.relname='analysis_jobs'
              AND g.privilege_type='SELECT' AND g.grantee<>c.relowner
              AND has_schema_privilege(g.grantee,n.oid,'USAGE')""")
        team_readers = [row[0] for row in cursor.fetchall()]
        for role in team_readers:
            identifier = sql.Identifier(role)
            cursor.execute(sql.SQL('GRANT USAGE ON SCHEMA analytics TO {}').format(identifier))
            relations = sql.SQL(', ').join(sql.Identifier('analytics', name)
                                           for name in ['dataset_catalog', *TABLES])
            cursor.execute(sql.SQL('GRANT SELECT ON {} TO {}').format(relations, identifier))
            for name in ['dataset_catalog', *TABLES]:
                cursor.execute("SELECT has_schema_privilege(%s,'analytics','USAGE') "
                               "AND has_table_privilege(%s,%s,'SELECT')", (role,role,'analytics.'+name))
                if not cursor.fetchone()[0]:
                    raise ValueError('An existing team reader cannot read the serving catalog or tables.')
        results['existing_named_serving_readers_can_read_analytics'] = True
    engine.dispose()
    print('Published PostgreSQL analytics release', batch_id, counts, flush=True)
    return {'batch_id':batch_id, 'row_counts':counts, 'checks':results,
            'existing_team_read_roles_verified':len(team_readers)}


def publish_mongo_catalog():
    access = json.loads((ROOT/'reports/data_access.json').read_text(encoding='utf-8'))['mongodb']
    raw = {'source_snapshot':access['source_snapshot']}
    cleaned = dict(raw, clean_version=access['clean_version'])
    definitions = [
        ('raw_pages', raw, 'One original API response page', 'Original JSON wrapper under payload with query and file provenance.'),
        ('collection_manifests', raw, 'One original manifest or checkpoint', 'Collection settings, progress and acquisition counts.'),
        ('clean_job_summaries', cleaned, 'One canonical provider job per version', 'Clean text and dates, query provenance and nested locations.'),
        ('clean_pay_ranges', cleaned, 'One source pay range per version', 'Decimal dollar amounts, original currency/period and eligibility.'),
        ('ingestion_runs', cleaned, 'One completed import per snapshot and version', 'Version and counts for the original and processed collections.'),
    ]
    client, database = mongo_database()
    try:
        catalog = []
        for name, filters, grain, purpose in definitions:
            count = database[name].count_documents(filters)
            if not count:
                raise ValueError(f'No verified Milestone 2 documents in {name} for the stored version.')
            catalog.append({'_id':name,'filter':filters,'row_grain':grain,'document_count':count,
                            'purpose':purpose,'related_serving_layer':'PostgreSQL analytics'})
        for document in catalog:
            database.dataset_catalog.replace_one({'_id':document['_id']},document,upsert=True)
        published = {d['_id']:d for d in database.dataset_catalog.find({'_id':{'$in':[r['_id'] for r in catalog]}})}
        if published != {d['_id']:d for d in catalog}:
            raise ValueError('MongoDB collection guide did not reconcile.')
        print('Verified MongoDB dataset_catalog with',len(catalog),'entries.',flush=True)
        return {'database':database.name,'collections':catalog}
    finally:
        client.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--postgres-only', action='store_true', help='Refresh SQL without touching MongoDB metadata.')
    args = parser.parse_args()
    report = {'postgresql':publish_postgres()}
    if not args.postgres_only:
        report['mongodb'] = publish_mongo_catalog()
    write_json(ROOT/'reports/milestone3/serving_quality.json',report)
