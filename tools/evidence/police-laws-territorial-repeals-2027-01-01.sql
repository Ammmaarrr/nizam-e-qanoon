-- D-455 (1 Jan 2027): the Police Act, 1861 was served as current law in every province; a live answer in Punjab cited its s.55
-- for a refused FIR. Idempotent: a row is inserted only when no standing row says the same. Then: tools/refresh_serving.py, audit.
--
-- The recorders refuse these on purpose: the repealer is a Chief Executive's Order, not an Act, and Sindh once revived the
-- repealed law. Read from the released texts:
-- 1. Police Order, 2002 (document 4057) Art. 185(1): "The Police Act, 1861, (V of 1861), hereinafter referred to as the said
--    Act, is hereby repealed:"; Art. 1(2)-(3): it extends to the whole of Pakistan and comes into force at once "except in the
--    Islamabad Capital Territory where it shall come into force on the date the local governments assume office". So: Punjab, KP
--    and Balochistan. NOT Islamabad: whether and when the Order came into force there is not shown, and the Act stays served.
--    The date: the Sindh Act XXII of 2011 s.2 revives the Act "as it stood on 13th August, 2002", the day before the Order.
-- 2. Sindh: the Act was revived in 2011 and repealed again by Sindh Act XI of 2019 (document 4055) s.185(1), which revives the
--    Police Order. The 2019 Act's own date is not recorded, so no date is given.
-- 3. The Police Order itself in Balochistan: Balochistan Act X of 2011 (document 5841) s.46(1): "The application of the Police
--    Order, 2002, ... to the extent of Balochistan Province is hereby repealed:", in force at once; enacted 24 August 2011.
-- Left alone: KP Act II of 2017 s.141 repeals only those provisions of the Order that it replaces, so the Order stays served in KP.
BEGIN;

INSERT INTO territorial_repeal
       (repealed_observation_id, repealed_expression_ordinal, repealing_observation_id, repealing_expression_ordinal,
        repealing_source_block_id, repealing_relative_path, territory, clause_text, matched_title, matched_year,
        repealed_on, repealed_on_basis, assertion, method, evidence, recorded_by)
SELECT a.source_observation_id, a.expression_ordinal, b.source_observation_id, b.expression_ordinal, p.first_block,
       x.rel, x.territory, x.clause, a.short_title, a.year, x.on_, x.basis, 'repealed', 'nizam.territorial_repeal_read/1',
       jsonb_build_object('reviewer_type', 'assistant', 'decision', 'D-455', 'repealed_instrument_id_at_record', a.id,
                          'repealing_instrument_id_at_record', b.id),
       'claude.police-laws/1'
  FROM (VALUES
    (3681, 4057, 'ch_XIX.s_185', 'punjab', 'The Police Act, 1861, (V of 1861), hereinafter referred to as the said Act, is hereby repealed:',
     DATE '2002-08-14', 'Sindh Act XXII of 2011 s.2 revives the Act as it stood on 13th August, 2002, the day before the Order'),
    (3681, 4057, 'ch_XIX.s_185', 'kp', 'The Police Act, 1861, (V of 1861), hereinafter referred to as the said Act, is hereby repealed:',
     DATE '2002-08-14', 'Sindh Act XXII of 2011 s.2 revives the Act as it stood on 13th August, 2002, the day before the Order'),
    (3681, 4057, 'ch_XIX.s_185', 'balochistan', 'The Police Act, 1861, (V of 1861), hereinafter referred to as the said Act, is hereby repealed:',
     DATE '2002-08-14', 'Sindh Act XXII of 2011 s.2 revives the Act as it stood on 13th August, 2002, the day before the Order'),
    (3681, 4055, 'ch_XIX.s_185.ss_1', 'sindh', 'The Police Act, 1861, (V of 1861), hereinafter referred to as the said Act, is hereby repealed:',
     NULL::date, NULL::text),
    (4057, 5841, 's_46.ss_1', 'balochistan', 'The application of the Police Order, 2002, (hereinafter referred to as the said order) to the extent of Balochistan Province is hereby repealed:',
     DATE '2011-08-24', 'the repealing Act was enacted on 24 August 2011 and comes into force at once')
  ) AS x(repealed_doc, repealing_doc, rel, territory, clause, on_, basis)
  JOIN instrument a ON a.document_id = x.repealed_doc AND a.is_active AND a.duplicate_of IS NULL
  JOIN instrument b ON b.document_id = x.repealing_doc AND b.is_active
  JOIN provision p ON p.instrument_id = b.id AND p.is_active AND subpath(p.path, 3)::text = x.rel
 WHERE NOT EXISTS (SELECT 1 FROM territorial_repeal t WHERE t.repealed_observation_id = a.source_observation_id
                     AND t.repealed_expression_ordinal = a.expression_ordinal AND t.territory = x.territory AND t.assertion = 'repealed');

SELECT territory, matched_title, repealed_on, repealing_relative_path FROM territorial_repeal WHERE recorded_by = 'claude.police-laws/1' ORDER BY 2, 1;
COMMIT;
