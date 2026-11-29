-- 29 Nov 2026, D-186. Two copies of the Limitation Act 1908 held while re-segmented and re-verified:
--  * federal (document 4237, observation 107): Articles 24 and 101 serve their starting point before their period (the
--    page prints both cells in one block with the period between); two page readings re-read (retire-limitation-
--    federal-p20-p30-2026-11-29.sql).
--  * Punjab (document 4006): the First Schedule's Articles are clauses, Articles 5-31 sit under Part III (not IV),
--    blocks setting several cells in one ran rows together (Article 16 served no period or starting point), s.29's
--    sub-sections (2)-(4) hang under a false 'section 3' (the note number '3.'), and 31 page-foot notes are served
--    inside provisions. Page readings in tools/evidence/limitation-schedule-punjab-2026-11-29/.
BEGIN;
INSERT INTO extraction_verification (document_id, verifier, reference_extractor, outcome, problems, hints, detail)
SELECT d, 'nizam.verify_text_quality/2', 'assistant-page-review-hold', 'review', jsonb_build_array(p), '[]'::jsonb,
       jsonb_build_object('reason', r,
                          'reverify', 'verify_text_quality and the full verifier chain are re-run after the repair')
  FROM (VALUES
        (4237, 'pp20, 30 Articles 24 and 101 serve their starting point before their period',
         'two Articles of the First Schedule serve their cells out of column order; taken out of the release while '
         're-read and re-verified'),
        (4006, 'pp13-47 First Schedule Articles as clauses under the wrong Parts, rows run together (Art. 16 has no '
               'period), false s.3 inside s.29, page-foot notes inside provisions',
         'the First Schedule and s.29 are mis-segmented; taken out of the release while repaired and re-verified'))
       AS h(d, p, r)
 WHERE EXISTS (SELECT 1 FROM v_release_instrument v WHERE v.document_id = h.d)
   AND NOT EXISTS (SELECT 1 FROM extraction_verification e
                    WHERE e.document_id = h.d AND e.reference_extractor = 'assistant-page-review-hold'
                      AND e.verified_at > (SELECT max(v.verified_at) FROM extraction_verification v
                                            WHERE v.document_id = h.d
                                              AND v.reference_extractor <> 'assistant-page-review-hold'));
COMMIT;
