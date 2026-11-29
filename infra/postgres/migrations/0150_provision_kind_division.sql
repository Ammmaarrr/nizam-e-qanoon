-- 0150  A provision kind for a schedule's printed Divisions (DECISION-LOG D-185).
--
-- The Limitation Act 1908's First Schedule prints three Divisions -- FIRST DIVISION : SUITS (Parts I to X), SECOND
-- DIVISION : APPEALS and THIRD DIVISION : APPLICATIONS -- each over its own Articles. A Division is neither a Part (the
-- First Division holds Parts) nor a Chapter, and naming it either would print a wrong heading ("Part FIRST DIVISION").
-- The reader already treats `division` as a container (apps/mobile reader.dart, nizam/storage/library_read.py); the
-- enum had no such value. Path segment: div_ (nizam/corpus/segment.py assign_paths).
--
-- ADD VALUE cannot run inside a transaction block that later uses the value; nothing here uses it.

ALTER TYPE provision_kind ADD VALUE IF NOT EXISTS 'division' AFTER 'chapter';
