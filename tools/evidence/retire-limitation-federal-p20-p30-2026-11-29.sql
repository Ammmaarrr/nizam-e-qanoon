-- D-186 (29 Nov 2026): doc 4237 (Limitation Act 1908, federal), observation 107. Two of D-185's 35 page readings are
-- superseded: pages 20 and 30 printed Articles 24 and 101's description and starting point in one block, the period
-- between them, so the served text read description, starting point, period. The re-built readings give each row its
-- starting point as a trailing piece of its own block (segmenter: one trailing piece, D-186), in column order.
-- Retired, not deleted (retired_at; precedent retire-3696-v4-readings-2026-10-16.sql): the record of what was first
-- recorded stays. The other 33 readings are unchanged and stay active.
BEGIN;
DO $$ BEGIN
  IF (SELECT count(*) FROM segmentation_curation_patch
       WHERE source_observation_id = 107 AND retired_at IS NULL
         AND created_at = '2026-11-28 19:04:13.269936+00') <> 35
     OR (SELECT count(*) FROM segmentation_curation_patch
          WHERE source_observation_id = 107 AND retired_at IS NULL
            AND created_at = '2026-11-28 19:04:13.269936+00' AND page_no IN (20, 30)) <> 2
  THEN RAISE EXCEPTION 'observation 107: expected the 35 D-185 readings active, one each on pages 20 and 30'; END IF;
END $$;
UPDATE segmentation_curation_patch
   SET retired_at = now()
 WHERE source_observation_id = 107 AND retired_at IS NULL
   AND created_at = '2026-11-28 19:04:13.269936+00' AND page_no IN (20, 30);
DO $$ BEGIN
  IF (SELECT count(*) FROM segmentation_curation_patch
       WHERE source_observation_id = 107 AND retired_at IS NULL
         AND created_at = '2026-11-28 19:04:13.269936+00') <> 33
  THEN RAISE EXCEPTION 'observation 107: expected 33 D-185 readings left active'; END IF;
END $$;
COMMIT;
