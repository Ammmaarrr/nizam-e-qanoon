# Uncommitted corpus parser changes

Snapshot recorded on 3 December 2026. The working-copy change is in `nizam/corpus/segment.py`.

| Document | Change | Reason and verification |
| --- | --- | --- |
| 8955, Public Offices (Disqualification) Order, 1959 | Adds the source hash for the recital at block 2356336 on page 1 and recognizes its exact proclamation opening as a preamble. | The Gazette opens with “In pursuance of the Proclamation” and has no WHEREAS marker. The check requires the reviewed block, page and text hash. Verified in the live replay with all 11 numbered provisions. |
| 7156, Essential Supplies Act, 1957 | Extends the explicit source-reviewed clause opener to accept long roman numerals already recognized by the parser’s roman-numeral pattern. | The final schedule entry, “(xxv) Art Silk Fabrics.”, was otherwise absorbed into the previous entry. The override names the printed prefix and source block. The verified replay contains all 25 schedule entries. |
| 5701, Sind Deti Leti Act, 1939 | Accepts an explicit reviewed subsection opener with a hyphenated label and a quoted definition beginning with a lowercase letter. | The boundary before “(3-A) ‘tribunal’” was otherwise absorbed into the definition of “payment”. The named source block and exact printed prefix place it at its own citation path. The read-only prototype built all 23 sections. This reading is still awaiting recording. |

Earlier focused checks passed 57 reviewed-opener tests and 19 preamble tests after the changes for 7156 and 8955. A subsequent focused run passed 51 existing parser tests after the change for 5701.
