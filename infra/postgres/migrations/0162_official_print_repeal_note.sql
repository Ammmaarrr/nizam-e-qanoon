-- 0162  A repeal the official print notes, where the corpus does not hold the repealing law (DECISION-LOG D-422;
--       0095 territorial repeal, 0159 expiry; INV-5).
--
-- The Sindh eviction answer of 24 Dec 2026 served the Karachi Rent Restriction Act, 1953 as "In force". The official
-- Pakistan Code print of that Act (fetched 27 Dec 2026, sha256 5c7e8035...ecb5b, page 3) prints under its title:
-- "This Act has been repealed in its application to areas other than Cantonment areas by the West Pakistan Ordinance
-- No. 38 of 1962, s. 3 (1) (with effect from the 1st July, 1963), see Gazette of West Pakistan, 1963, Ext., P. 2889."
-- Our held text (document 2940) is an older print without that note, and the corpus does not hold W.P. Ordinance 38
-- of 1962, so neither statutory_repeal (0066) nor territorial_repeal (0095) can carry it: both need the repealing
-- law's own text block. The owner's presumption of force (D-039) covers only laws whose force cannot be verified.
--
-- official_print_repeal_note: the official print of the law ITSELF notes its repeal in one territory. Each row keeps
-- the note's words verbatim, the print's URL, its sha256, the page, when it was fetched and where the file is kept,
-- the repealing law as printed, the date the note gives, and a scope:
--   'whole'                     the note repeals it in that territory;
--   'outside_cantonment_areas'  the note keeps it only in Cantonment areas. The corpus has no unit smaller than a
--                               province, so the territory stops being served; the reason says so, and in a
--                               cantonment the Cantonments Rent Restriction Act, 1963 (s.1(2) "all the cantonments in
--                               Pakistan", s.5 effect over any other law) is the law the corpus serves.
-- Append-only, latest assertion wins per (law, territory). v_instrument_currency counts a standing note as an exit
-- from that territory, as it counts a territorial repeal; a law that has left every territory it reached is
-- not_current, reason 'repealed_official_print_note' or 'repealed_outside_cantonments_official_print' where every
-- exit is such a note. Rows: tools/evidence/official-print-repeals-2026-12-27.sql. Then tools/refresh_serving.py.
--
-- REVERSAL: re-create 0159's v_instrument_currency; drop v_official_print_repeal_note_current and the table
-- (irreversible once a row exists, docs/03 §9).

BEGIN;
SET LOCAL lock_timeout = '10s';

CREATE TABLE official_print_repeal_note (
    id                            bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    repealed_observation_id       bigint NOT NULL REFERENCES source_observation(id) ON DELETE RESTRICT,
    repealed_expression_ordinal   smallint NOT NULL CHECK (repealed_expression_ordinal >= 0),
    territory                     text NOT NULL
                                  CHECK (territory IN ('punjab', 'sindh', 'kp', 'balochistan', 'ict', 'ajk', 'gb')),
    scope                         text NOT NULL CHECK (scope IN ('whole', 'outside_cantonment_areas')),
    effective_from                date NOT NULL,
    effective_from_basis          text NOT NULL CHECK (btrim(effective_from_basis) <> ''),
    note_text                     text NOT NULL CHECK (btrim(note_text) <> ''),
    repealed_by_printed           text NOT NULL CHECK (btrim(repealed_by_printed) <> ''),
    print_url                     text NOT NULL CHECK (print_url ~ '^https://'),
    print_sha256                  text NOT NULL CHECK (print_sha256 ~ '^[0-9a-f]{64}$'),
    print_page                    integer NOT NULL CHECK (print_page > 0),
    print_fetched_at              timestamptz NOT NULL,
    print_archive_path            text NOT NULL CHECK (btrim(print_archive_path) <> ''),
    assertion                     text NOT NULL CHECK (assertion IN ('repealed', 'withdrawn')),
    method                        text NOT NULL CHECK (btrim(method) <> ''),
    evidence                      jsonb NOT NULL CHECK (coalesce(jsonb_typeof(evidence) = 'object'
                                                         AND btrim(evidence->>'reviewer_type') <> '', false)),
    recorded_by                   text NOT NULL CHECK (btrim(recorded_by) <> ''),
    recorded_at                   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX official_print_repeal_note_key
    ON official_print_repeal_note (repealed_observation_id, repealed_expression_ordinal, territory,
                                   recorded_at DESC, id DESC);

CREATE FUNCTION check_official_print_repeal_note() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP <> 'INSERT' THEN
        RAISE EXCEPTION 'official_print_repeal_note is append-only';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM source_observation WHERE id = NEW.repealed_observation_id AND outcome = 'landed') THEN
        RAISE EXCEPTION 'the repealed law''s observation must have landed';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER official_print_repeal_note_guard
BEFORE INSERT OR UPDATE OR DELETE ON official_print_repeal_note
FOR EACH ROW EXECUTE FUNCTION check_official_print_repeal_note();
CREATE TRIGGER official_print_repeal_note_no_truncate
BEFORE TRUNCATE ON official_print_repeal_note
FOR EACH STATEMENT EXECUTE FUNCTION check_official_print_repeal_note();

CREATE VIEW v_official_print_repeal_note_current AS
WITH latest AS (
    SELECT DISTINCT ON (repealed_observation_id, repealed_expression_ordinal, territory) *
      FROM official_print_repeal_note
     ORDER BY repealed_observation_id, repealed_expression_ordinal, territory, recorded_at DESC, id DESC)
SELECT l.*, repealed.id AS repealed_instrument_id
  FROM latest l
  JOIN instrument repealed ON repealed.source_observation_id = l.repealed_observation_id
                          AND repealed.expression_ordinal = l.repealed_expression_ordinal
                          AND repealed.is_active AND repealed.duplicate_of IS NULL
 WHERE l.assertion = 'repealed';

COMMENT ON TABLE official_print_repeal_note IS
  'Append-only: the official print of a law notes its repeal in one territory, where the corpus does not hold the '
  'repealing law. Verbatim note, print URL, sha256, page, fetch time and archive path. Latest assertion wins per law '
  'and territory. Read by v_instrument_currency as a territory exit (0162, D-422).';

-- 0159's definition, read back from the database, with the print notes joining the territory exits (same columns,
-- so mv_instrument_serving and operative_provision above it stand)
CREATE OR REPLACE VIEW v_instrument_currency AS
SELECT i.id AS instrument_id,
    c.currency,
    c.reason,
    c.not_current_from,
    r.reach AS territory_reach,
        CASE
            WHEN i.jurisdiction::text <> 'fed'::text THEN 'own_territory'::text
            WHEN ext.value IS NOT NULL THEN 'printed_extent_clause'::text
            WHEN r.reach = ARRAY['punjab'::text, 'sindh'::text, 'kp'::text, 'balochistan'::text, 'ict'::text] THEN 'jurisdiction_default'::text
            ELSE 'title_named_territory'::text
        END AS extent_basis,
    tx.exits AS territory_exits
   FROM v_release_instrument i
     LEFT JOIN v_instrument_metadata_current ext ON ext.instrument_id = i.id AND ext.field = 'territorial_extent'::text
     CROSS JOIN LATERAL ( SELECT
                CASE
                    WHEN i.jurisdiction::text = 'fed'::text AND ext.value IS NOT NULL THEN string_to_array(ext.value, ','::text)
                    ELSE territory_reach3(i.jurisdiction::text, COALESCE(i.display_title, i.short_title), i.source_url)
                END AS reach) r
     LEFT JOIN LATERAL ( SELECT jsonb_object_agg(e.territory, e.from_date) AS exits,
            array_agg(e.territory) AS gone,
            max(e.from_date) AS last_exit,
            bool_and(e.by_note) AS all_by_note,
            bool_and(e.outside_cantonments) AS all_outside_cantonments
           FROM ( SELECT x.territory,
                    min(x.effective_from) AS from_date,
                    bool_and(x.by_note) AS by_note,
                    bool_and(x.outside_cantonments) AS outside_cantonments
                   FROM ( SELECT tr.territory, tr.effective_from, false AS by_note, false AS outside_cantonments
                           FROM v_territorial_repeal_current tr
                          WHERE tr.repealed_instrument_id = i.id
                        UNION ALL
                         SELECT n.territory, n.effective_from, true, n.scope = 'outside_cantonment_areas'
                           FROM v_official_print_repeal_note_current n
                          WHERE n.repealed_instrument_id = i.id) x
                  GROUP BY x.territory) e) tx ON true
     LEFT JOIN v_instrument_metadata_current st ON st.instrument_id = i.id AND st.field = 'status'::text
     LEFT JOIN instrument rep ON rep.id = i.repealed_by_id
     LEFT JOIN LATERAL ( SELECT s.superseding_instrument_id,
            s.basis,
            (s.evidence ->> 'not_current_from'::text)::date AS stopped_by
           FROM v_instrument_supersession_current s
          WHERE s.superseded_instrument_id = i.id
          ORDER BY s.recorded_at, s.id
         LIMIT 1) sup ON true
     LEFT JOIN instrument succ ON succ.id = sup.superseding_instrument_id
     LEFT JOIN source_observation o ON o.id = i.source_observation_id
     CROSS JOIN LATERAL ( SELECT cardinality(r.reach) > 0 AND tx.gone IS NOT NULL AND r.reach <@ tx.gone AS gone_everywhere) g
     CROSS JOIN LATERAL ( SELECT
                CASE
                    WHEN i.status = 'repealed'::lifecycle_state THEN 'not_current'::text
                    WHEN i.status = 'lapsed'::lifecycle_state THEN 'not_current'::text
                    WHEN i.repealed_by_id IS NOT NULL THEN 'not_current'::text
                    WHEN sup.superseding_instrument_id IS NOT NULL THEN 'not_current'::text
                    WHEN st.basis = 'portal_repeal_note'::text THEN 'not_current'::text
                    WHEN g.gone_everywhere THEN 'not_current'::text
                    WHEN cardinality(r.reach) = 0 THEN 'historical'::text
                    WHEN st.basis = 'pre_independence_not_from_a_consolidated_code'::text THEN 'historical'::text
                    WHEN st.basis ~ '^subordinate_[a-z]+_enabling_law_historical$'::text THEN 'historical'::text
                    WHEN i.status = 'in_force'::lifecycle_state THEN 'current'::text
                    ELSE 'current_unverified'::text
                END AS currency,
                CASE
                    WHEN i.status = 'repealed'::lifecycle_state THEN 'repealed'::text
                    WHEN i.status = 'lapsed'::lifecycle_state THEN 'ordinance_lapsed'::text
                    WHEN i.repealed_by_id IS NOT NULL THEN 'repealed_date_not_established'::text
                    WHEN sup.basis = 'later_law_records_expiry'::text THEN 'expired_recorded_by_later_law'::text
                    WHEN sup.basis = 'supersession_clause'::text THEN 'superseded_by_later_instrument'::text
                    WHEN sup.superseding_instrument_id IS NOT NULL THEN 'replaced_by_later_act'::text
                    WHEN st.basis = 'portal_repeal_note'::text THEN 'official_portal_marks_repealed'::text
                    WHEN g.gone_everywhere AND tx.all_outside_cantonments THEN 'repealed_outside_cantonments_official_print'::text
                    WHEN g.gone_everywhere AND tx.all_by_note THEN 'repealed_official_print_note'::text
                    WHEN g.gone_everywhere THEN 'repealed_in_each_territory'::text
                    WHEN cardinality(r.reach) = 0 THEN 'law_of_a_place_outside_pakistan'::text
                    WHEN st.basis = 'pre_independence_not_from_a_consolidated_code'::text THEN 'pre_1947_text_not_in_official_consolidation'::text
                    WHEN i.status = 'in_force'::lifecycle_state THEN st.basis
                    ELSE COALESCE(st.basis, 'not_assessed'::text)
                END AS reason,
                CASE
                    WHEN i.status = 'repealed'::lifecycle_state THEN i.repealed_on
                    WHEN i.status = 'lapsed'::lifecycle_state THEN ordinance_latest_lapse(i.jurisdiction::text, i.enacted_on, i.year::integer)
                    WHEN i.repealed_by_id IS NOT NULL THEN COALESCE(rep.commenced_on, rep.enacted_on, make_date(rep.year::integer, 1, 1))
                    WHEN sup.basis = 'later_law_records_expiry'::text THEN sup.stopped_by
                    WHEN sup.superseding_instrument_id IS NOT NULL THEN COALESCE(succ.enacted_on, make_date(succ.year::integer, 1, 1))
                    WHEN st.basis = 'portal_repeal_note'::text THEN COALESCE(o.fetched_at::date, CURRENT_DATE)
                    WHEN g.gone_everywhere THEN tx.last_exit
                    WHEN cardinality(r.reach) = 0 THEN '1947-08-15'::date
                    WHEN st.basis = 'pre_independence_not_from_a_consolidated_code'::text THEN '1947-08-15'::date
                    WHEN st.basis ~ '^subordinate_[a-z]+_enabling_law_historical$'::text THEN '1947-08-15'::date
                    ELSE NULL::date
                END AS not_current_from) c;

COMMIT;
