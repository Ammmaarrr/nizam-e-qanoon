-- D-455: two served names hold U+FFFD where the law prints an apostrophe (the catalogue's encoding was lost on the way in, and
-- the tool assertion of 11 Nov copied it): a citation rendered "West Pakistan Agriculturists? Loans Act, 1958". Names as
-- printed on the laws' own first pages. Append-only; the newest assertion stands. Then tools/apply_instrument_metadata.py --apply.
BEGIN;

WITH d(doc, name, quote) AS (VALUES
  (2190, 'West Pakistan Agriculturists’ Loans Act, 1958', 's.1(1): "This Act may be called the West Pakistan Agriculturists’ Loans Act, 1958."'),
  (2544, 'West Pakistan Hindu Women’s Rights to Agricultural Land Ordinance, 1959', 'page 1, the title as printed')
)
INSERT INTO instrument_metadata_assertion
       (source_observation_id, expression_ordinal, field, value, assertion, basis, method, evidence, recorded_by)
SELECT i.source_observation_id, i.expression_ordinal, 'display_title', d.name, 'asserted', 'reviewed_corrected_name',
       'nizam.display_title_from_printed_text/1',
       jsonb_build_object('reviewer_type', 'claude', 'page_read', true, 'review_evidence', d.quote, 'corrected_from', i.short_title,
                          'reviewed_file', 'tools/evidence/display-titles-apostrophe-2027-01-02.sql', 'decision', 'DECISION-LOG D-455'),
       'claude'
  FROM d JOIN v_release_instrument i ON i.document_id = d.doc
 WHERE NOT EXISTS (SELECT 1 FROM v_instrument_metadata_current c
                    WHERE c.instrument_id = i.id AND c.field = 'display_title' AND c.value = d.name);

COMMIT;
