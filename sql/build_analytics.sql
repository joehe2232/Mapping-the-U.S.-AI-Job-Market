-- Milestone 3. Temporary tables are validated before publication by build_analytics.py.
-- Joins always preserve the intended ad, ad/geography, or ad/skill unit.
CREATE TEMP TABLE m3_ad ON COMMIT DROP AS
WITH membership AS (
    SELECT p.batch_id, e.entity_id AS ad_id, p.job_id, p.role, p.title, p.company,
           p.bls_soc, p.onet_soc, p.occupation_mapping, p.updated_utc,
           p.description_state, p.description <> '' AS has_description,
           p.work_arrangement, e.identity_conflict, p.retrieved_utc
    FROM clean.postings p JOIN clean.job_entities e USING (batch_id, job_id)
), facts AS (
    SELECT batch_id, ad_id, count(*) AS provider_job_count,
           bool_or(description_state = 'known' AND has_description) AS has_known_description,
           bool_or(identity_conflict) AS identity_review,
           bool_or(coalesce(work_arrangement = 'remote', false)) AS has_explicit_remote_member,
           min(retrieved_utc) AS retrieved_from_utc, max(retrieved_utc) AS retrieved_through_utc
    FROM membership GROUP BY batch_id, ad_id
), representative AS (
    SELECT DISTINCT ON (batch_id, ad_id)
           batch_id, ad_id, job_id AS representative_job_id, title, company AS employer,
           role, bls_soc, onet_soc, occupation_mapping
    FROM membership ORDER BY batch_id, ad_id, updated_utc DESC NULLS LAST, job_id
)
SELECT r.*, f.provider_job_count, f.has_known_description, f.identity_review,
       f.has_explicit_remote_member, f.retrieved_from_utc, f.retrieved_through_utc
FROM representative r JOIN facts f USING (batch_id, ad_id);

CREATE TEMP TABLE m3_ad_metro ON COMMIT DROP AS
WITH query_states AS (
    SELECT DISTINCT o.batch_id, o.query_state FROM staging.headcount_occurrences o
    JOIN audit.active_batch USING (batch_id)
), associations AS (
    SELECT e.batch_id, e.entity_id AS ad_id, l.bls_area AS metro_code,
           count(DISTINCT p.job_id) AS provider_jobs_at_metro,
           bool_or(q.query_state IS NOT NULL) AS has_sampled_state_location,
           array_agg(DISTINCT l.state_us ORDER BY l.state_us)
               FILTER (WHERE q.query_state IS NOT NULL) AS sampled_state_codes
    FROM clean.posting_locations l
    JOIN clean.postings p USING (batch_id, job_id)
    JOIN clean.job_entities e USING (batch_id, job_id)
    LEFT JOIN query_states q ON q.batch_id = l.batch_id AND q.query_state = l.state_us
    WHERE l.bls_area IS NOT NULL
    GROUP BY e.batch_id, e.entity_id, l.bls_area
)
SELECT a.*, b.metro_name, j.role, j.bls_soc, j.occupation_mapping, j.employer,
       j.has_explicit_remote_member, j.identity_review
FROM associations a JOIN m3_ad j USING (batch_id, ad_id)
JOIN (SELECT DISTINCT bls_area, metro_name FROM clean.bls_metro_benchmarks) b
    ON b.bls_area = a.metro_code;

CREATE TEMP TABLE m3_metro_soc ON COMMIT DROP AS
SELECT a.batch_id, a.metro_code, a.metro_name, a.bls_soc,
       b.occupational_title AS bls_occupation, b.employment AS bls_employment,
       b.employment_status AS bls_employment_status, b.annual_median_wage AS bls_annual_median_usd,
       b.wage_status AS bls_wage_status, b.source_release AS bls_release
FROM (SELECT DISTINCT batch_id, metro_code, metro_name, bls_soc FROM m3_ad_metro) a
LEFT JOIN clean.bls_metro_benchmarks b ON b.bls_area = a.metro_code AND b.bls_soc = a.bls_soc;

-- Equivalent comparison rules to serving.salary_comparisons. Small analyzed intermediates
-- keep planner estimates reasonable on the hosted instance.
CREATE TEMP TABLE m3_listing_metro ON COMMIT DROP AS
SELECT s.batch_id, s.job_id, s.posting_index, min(l.bls_area) AS metro_code
FROM clean.source_postings s JOIN clean.posting_locations l
  ON s.batch_id = l.batch_id AND s.job_id = l.job_id
 AND s.state_us = l.state_us AND lower(btrim(s.city)) = lower(btrim(l.city))
WHERE l.country = 'US' AND s.country IN ('US', 'USA', 'United States') AND l.bls_area IS NOT NULL
  AND s.posting_status = 'listed' AND s.remote IS DISTINCT FROM true
GROUP BY s.batch_id, s.job_id, s.posting_index
HAVING count(DISTINCT l.bls_area) = 1;
ANALYZE m3_listing_metro;
ANALYZE m3_ad;
ANALYZE m3_metro_soc;

CREATE TEMP TABLE m3_ad_metro_pay ON COMMIT DROP AS
WITH unique_ranges AS (
    SELECT g.batch_id, e.entity_id AS ad_id, g.metro_code,
           min(m.salary_min) AS advertised_min_usd, min(m.salary_max) AS advertised_max_usd,
           min(m.salary_midpoint) AS advertised_midpoint_usd
    FROM m3_listing_metro g
    JOIN clean.pay_ranges m USING (batch_id, job_id, posting_index)
    JOIN clean.job_entities e USING (batch_id, job_id)
    JOIN clean.postings p USING (batch_id, job_id)
    WHERE m.salary_eligible AND p.work_arrangement IS DISTINCT FROM 'remote'
    GROUP BY g.batch_id, e.entity_id, g.metro_code
    HAVING count(DISTINCT (m.salary_min, m.salary_max)) = 1
)
SELECT u.*, b.metro_name, j.role, j.bls_soc, j.occupation_mapping, j.employer,
       b.bls_annual_median_usd, b.bls_release,
       u.advertised_midpoint_usd - b.bls_annual_median_usd AS midpoint_gap_usd,
       100 * (u.advertised_midpoint_usd / b.bls_annual_median_usd - 1) AS midpoint_gap_pct,
       CASE WHEN u.advertised_min_usd > b.bls_annual_median_usd THEN 'entirely_above'
            WHEN u.advertised_max_usd < b.bls_annual_median_usd THEN 'entirely_below'
            ELSE 'includes_bls_median' END AS range_vs_bls,
       g.has_sampled_state_location, j.identity_review
FROM unique_ranges u JOIN m3_ad j USING (batch_id, ad_id)
JOIN m3_metro_soc b ON b.batch_id = u.batch_id AND b.metro_code = u.metro_code AND b.bls_soc = j.bls_soc
JOIN m3_ad_metro g ON g.batch_id = u.batch_id AND g.ad_id = u.ad_id AND g.metro_code = u.metro_code
WHERE b.bls_annual_median_usd > 0;

CREATE TEMP TABLE m3_ad_skill ON COMMIT DROP AS
SELECT DISTINCT e.batch_id, e.entity_id AS ad_id, s.skill
FROM clean.posting_skills s JOIN clean.job_entities e USING (batch_id, job_id);

CREATE TEMP TABLE m3_role_skill_reference ON COMMIT DROP AS
SELECT r.batch_id, r.role, r.onet_soc, o.occupation AS onet_occupation,
       r.occupation_mapping, d.skill, count(DISTINCT a.skill_example) AS onet_matching_examples
FROM clean.role_mappings r JOIN clean.onet_occupations o USING (onet_soc)
CROSS JOIN m3_skill_dictionary d
LEFT JOIN clean.onet_skill_aliases a ON a.onet_soc = r.onet_soc AND a.skill = d.skill
GROUP BY r.batch_id, r.role, r.onet_soc, o.occupation, r.occupation_mapping, d.skill;

CREATE TEMP TABLE m3_ad_state_salary ON COMMIT DROP AS
WITH query_states AS (
    SELECT DISTINCT o.batch_id, o.query_state FROM staging.headcount_occurrences o
    JOIN audit.active_batch USING (batch_id)
), member_states AS (
    SELECT DISTINCT l.batch_id, e.entity_id AS ad_id, l.job_id, l.state_us AS state_code
    FROM clean.posting_locations l JOIN clean.job_entities e USING (batch_id, job_id)
    JOIN query_states q ON q.batch_id = l.batch_id AND q.query_state = l.state_us
), source_evidence AS (
    SELECT s.batch_id, s.job_id, s.state_us AS state_code,
           count(DISTINCT s.posting_index) AS listed_source_count,
           bool_or(coalesce(m.source_salary_observed, false)) AS observed,
           bool_and(s.pay_state = 'source_omitted') AS all_omitted
    FROM clean.source_postings s LEFT JOIN clean.pay_ranges m USING (batch_id, job_id, posting_index)
    WHERE s.posting_status = 'listed' AND s.state_us IS NOT NULL
    GROUP BY s.batch_id, s.job_id, s.state_us
), state_evidence AS (
    SELECT s.batch_id, s.ad_id, s.state_code,
           sum(coalesce(e.listed_source_count, 0))::bigint AS matched_member_listing_links,
           bool_or(coalesce(e.observed, false)) AS observed,
           bool_and(coalesce(e.all_omitted, false)) AS all_omitted
    FROM member_states s LEFT JOIN source_evidence e USING (batch_id, job_id, state_code)
    GROUP BY s.batch_id, s.ad_id, s.state_code
)
SELECT s.batch_id, s.ad_id, s.state_code, a.role, a.employer, s.matched_member_listing_links,
       CASE WHEN s.observed THEN 'salary_observed'
            WHEN s.all_omitted THEN 'source_omitted'
            WHEN s.matched_member_listing_links = 0 THEN 'no_local_listed_source'
            ELSE 'unresolved_source_pay' END AS salary_evidence
FROM state_evidence s JOIN m3_ad a USING (batch_id, ad_id);

CREATE TEMP TABLE m3_release ON COMMIT DROP AS
SELECT b.batch_id, b.manifest_sha256 AS source_and_cleaning_fingerprint,
       b.page_count AS headcount_pages, b.occurrence_count AS headcount_occurrences,
       b.unique_jobs AS headcount_provider_ids, now() AS refreshed_at_utc,
       (SELECT string_agg(DISTINCT source_release, ', ' ORDER BY source_release) FROM raw.oews_metro) AS bls_release,
       (SELECT string_agg(DISTINCT source_release, ', ' ORDER BY source_release) FROM raw.onet_occupation) AS onet_release
FROM audit.headcount_batches b JOIN audit.active_batch USING (batch_id);
