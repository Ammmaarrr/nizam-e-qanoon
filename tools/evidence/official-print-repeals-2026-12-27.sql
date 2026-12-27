-- D-422 (27 Dec 2026): rent laws served as current in Sindh that are not law there (the Sindh eviction answer of
-- 24 Dec 2026, D-418; D-417 open item). Idempotent: each row is inserted only when no standing row says the same.
-- Then: tools/apply_statutory_repeals.py, tools/refresh_serving.py, audit.
--
-- 1. The Karachi Rent Restriction Act, 1953 (document 2940). The corpus does not hold the repealing law, so the
--    official print's own note is recorded (migration 0162). Read on 27 Dec 2026 from
--    https://pakistancode.gov.pk/pdffiles/administrator43948dd87dbd8f689bcb2d1583247464.pdf (13 pages, sha256
--    5c7e80354269137e5e7b12fc2f830538b0e95674d5f2a057f7c016ea319ecb5b), page 3, under the Act's title; the file is
--    kept at E:\nizam-data\evidence\official-prints\. Our held text is an older print of the same URL without the note.
-- 2. The Sind Rent Restriction Act, 1952 (document 9414). The West Pakistan Urban Rent Restriction Ordinance, 1959
--    (document 7466, released) prints in s.21(1), page 19: "Repeal, 21. (1) The following enactments are hereby
--    repealed:" and, as clause (iv), "the Sind Rent Restriction Act, 1952." (the OCR of that page garbles s.21(1)'s
--    own line, not clause (iv)). record_statutory_repeals never matched it: it looks for the repealed law only in the
--    repealer's own jurisdiction, and the 1959 Ordinance is held as a federal-text (West Pakistan) law while the
--    1952 Act is held under Sindh; the clause also sits in a Schedule node the OCR made. The date: the Ordinance was
--    promulgated on 23 February 1959 (its enacted_on); its s.1(4) deems its other provisions to have taken effect on
--    the expiry of the 1957 Act (25 January 1958, D-420), so the promulgation date is the latest the repeal can be.
BEGIN;

INSERT INTO official_print_repeal_note
       (repealed_observation_id, repealed_expression_ordinal, territory, scope, effective_from, effective_from_basis,
        note_text, repealed_by_printed, print_url, print_sha256, print_page, print_fetched_at, print_archive_path,
        assertion, method, evidence, recorded_by)
SELECT i.source_observation_id, i.expression_ordinal, 'sindh', 'outside_cantonment_areas', DATE '1963-07-01',
       'the note prints "(with effect from the 1st July, 1963)"',
       'This Act has been repealed in its application to areas other than Cantonment areas by the West Pakistan '
       'Ordinance No. 38 of 1962, s. 3 (1) (with effect from the 1st July, 1963), see Gazette of West Pakistan, 1963, '
       'Ext., P. 2889.',
       'West Pakistan Ordinance No. 38 of 1962, s. 3 (1)',
       'https://pakistancode.gov.pk/pdffiles/administrator43948dd87dbd8f689bcb2d1583247464.pdf',
       '5c7e80354269137e5e7b12fc2f830538b0e95674d5f2a057f7c016ea319ecb5b', 3, TIMESTAMPTZ '2026-12-27 00:00:00+05',
       'E:\nizam-data\evidence\official-prints\karachi_rent_restriction_act_1953.pdf',
       'repealed', 'nizam.official_print_repeal_note/1',
       jsonb_build_object(
         'reviewer_type', 'assistant',
         'held_document_id', 2940,
         'held_print_lacks_note', true,
         'extent_printed', '(2) It extends to the 2[Karachi Division].',
         'cantonments', 'In a cantonment the Cantonments Rent Restriction Act, 1963 (document 2890) applies: s.1(2) '
                        '"It extends to all the cantonments in Pakistan." and s.5 gives its provisions effect '
                        'notwithstanding anything inconsistent in any other law.',
         'owner_decision', 'owner presumption of force (16 Nov 2026) covers only laws whose force cannot be verified '
                           '(D-039); D-417 open item; owner 27 Dec 2026: start with L1',
         'decision', 'D-422'),
       'claude.official-print-repeals/1'
  FROM instrument i
 WHERE i.document_id = 2940 AND i.is_active AND i.duplicate_of IS NULL
   AND NOT EXISTS (SELECT 1 FROM v_official_print_repeal_note_current n
                    WHERE n.repealed_instrument_id = i.id AND n.territory = 'sindh');

INSERT INTO statutory_repeal
       (repealed_observation_id, repealed_expression_ordinal, repealing_observation_id, repealing_expression_ordinal,
        repealing_source_block_id, repealing_relative_path, clause_text, matched_title, matched_year, repealed_on,
        repealed_on_basis, assertion, method, evidence, recorded_by)
SELECT a.source_observation_id, a.expression_ordinal, b.source_observation_id, b.expression_ordinal,
       1806612, 'sch_SCHEDULE.cl_1946.cl_iv',
       'The following enactments are hereby repealed: ... (iv) the Sind Rent Restriction Act, 1952.',
       coalesce(a.display_title, a.short_title), 1952, DATE '1959-02-23',
       'the promulgation of W.P. Ordinance VI of 1959 (23 February 1959); its s.1(4) deems its other provisions to '
       'have taken effect on the expiry of the 1957 Act (25 January 1958), so this is the latest the repeal can be',
       'repealed', 'nizam.statutory_repeal_by_hand/1',
       jsonb_build_object(
         'reviewer_type', 'assistant',
         'rule', 'a whole-enactment repeal in a released law that the recorder could not read (cross-jurisdiction '
                 'West Pakistan repealer, OCR Schedule node); every quote checked against the released text blocks',
         'quotes', jsonb_build_array(
           jsonb_build_object('text_block', 1806608, 'page', 19, 'quote', 'Repeal, 21. (1) The following'),
           jsonb_build_object('text_block', 1806612, 'page', 19, 'quote', '(iv) the Sind Rent Restriction Act, 1952.')),
         'repealing_document_id', 7466, 'repealed_document_id', 9414,
         'also_listed', '(i) the Baluchistan Rent Control Regulation; (ii) the North West Frontier Province ... Control '
                        'Act, 1946; (iii) the Bahawalpur State Urban Rent Restriction Act, 1947',
         'owner_decision', 'owner presumption of force (16 Nov 2026) covers only laws whose force cannot be verified '
                           '(D-039); D-417 open item',
         'decision', 'D-422'),
       'claude.official-print-repeals/1'
  FROM instrument a, instrument b
 WHERE a.document_id = 9414 AND a.is_active AND a.duplicate_of IS NULL
   AND b.document_id = 7466 AND b.is_active AND b.duplicate_of IS NULL
   AND NOT EXISTS (SELECT 1 FROM v_statutory_repeal_current s
                    WHERE s.repealed_instrument_id = a.id AND s.repealing_instrument_id = b.id);

-- 3. Withdraw a row recorded wrongly by nizam.statutory_repeal_text/2: the Registered Designs Ordinance, 2000 s.36
--    repeals 'Clause (5) of section 2 and sections 43, 44, ... 53, and 54 of the Patents and Designs Act, 1911', a
--    part, not the Act. The Act stays repealed by the Patents Ordinance, 2000 s.106(1) ('The Patents and Designs Act,
--    1911 (Act II of 1911) is hereby repealed'), which the recorder reads (/3). Withdrawal is a later row (0066).
INSERT INTO statutory_repeal
       (repealed_observation_id, repealed_expression_ordinal, repealing_observation_id, repealing_expression_ordinal,
        repealing_source_block_id, repealing_relative_path, clause_text, matched_title, matched_year, repealed_on,
        repealed_on_basis, assertion, method, evidence, recorded_by)
SELECT s.repealed_observation_id, s.repealed_expression_ordinal, s.repealing_observation_id,
       s.repealing_expression_ordinal, s.repealing_source_block_id, s.repealing_relative_path, s.clause_text,
       s.matched_title, s.matched_year, NULL, NULL, 'withdrawn', 'nizam.statutory_repeal_by_hand/1',
       jsonb_build_object(
         'reviewer_type', 'assistant',
         'rule', 'the clause repeals parts of the Act (clause (5) of section 2 and sections 43-54), read whole by '
                 'nizam.statutory_repeal_text/2; the lead-in part rule of /3 (LEAD_PART) no longer reads it',
         'withdraws_row', s.id, 'still_repealed_by', 'Patents Ordinance, 2000 s.106(1)', 'decision', 'D-422'),
       'claude.official-print-repeals/1'
  FROM statutory_repeal s
 WHERE s.assertion = 'repealed' AND s.method = 'nizam.statutory_repeal_text/2'
   AND s.repealing_relative_path = 'ch_IX.s_36' AND s.matched_year = 1911
   AND s.clause_text ILIKE 'the Patents and Designs Act, 1911%'
   AND NOT EXISTS (SELECT 1 FROM statutory_repeal w
                    WHERE w.assertion = 'withdrawn' AND w.repealed_observation_id = s.repealed_observation_id
                      AND w.repealed_expression_ordinal = s.repealed_expression_ordinal
                      AND w.repealing_observation_id = s.repealing_observation_id
                      AND w.repealing_expression_ordinal = s.repealing_expression_ordinal
                      AND w.repealing_relative_path = s.repealing_relative_path);

COMMIT;
