-- 28 Nov 2026, D-185. The Limitation Act 1908, federal copy (document 4237, observation 107). Its First Schedule was
-- released as body text: 'THE FIRST SCHEDULE' (p14) opened nothing, the Articles were body sections and the Parts body
-- Parts, the 'contd.' headings opened seven false Parts, and the third column (time from which the period begins to
-- run) is served one row down throughout (Article 17 ends with Article 18's 'The date of the refusal to complete').
-- Held while re-segmented under the page readings in tools/evidence/limitation-schedule-2026-11-28/ and re-verified.
BEGIN;
INSERT INTO extraction_verification (document_id, verifier, reference_extractor, outcome, problems, hints, detail)
SELECT d, 'nizam.verify_text_quality/2', 'assistant-page-review-hold', 'review', jsonb_build_array(p), '[]'::jsonb,
       jsonb_build_object('reason', 'the First Schedule is served as body sections with each starting point one row '
                                    'down; taken out of the release while repaired and re-verified',
                          'reverify', 'verify_text_quality and the full verifier chain are re-run after the repair')
  FROM (VALUES (4237, 'pp14-47 First Schedule read as body text: Articles as sections, false Parts, the time column '
                      'shifted one row (Art. 17 serves Art. 18''s starting point)')) AS h(d, p)
 WHERE EXISTS (SELECT 1 FROM v_release_instrument r WHERE r.document_id = h.d)
   AND NOT EXISTS (SELECT 1 FROM extraction_verification e
                    WHERE e.document_id = h.d AND e.reference_extractor = 'assistant-page-review-hold'
                      AND e.verified_at > (SELECT max(v.verified_at) FROM extraction_verification v
                                            WHERE v.document_id = h.d
                                              AND v.reference_extractor <> 'assistant-page-review-hold'));
COMMIT;
