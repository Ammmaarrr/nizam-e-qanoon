# English → Urdu for legal text: NLLB-200 vs Qalb (preliminary)

Run: 2026-09-27, `compare_qalb_nllb.py`, 10 verbatim passages from the Ahmed appeal packet.
Systems: `facebook/nllb-200-distilled-600M` (the backend translator, same decoding settings) and
`Qalb-1.0-8B-Instruct` Q4_K_M via Ollama (first line of a zero-temperature completion).
Status: **preliminary**. The reading below is not a native-speaker rating. `rating_sheet.html` (blinded A/B,
`answer_key.json` unblinds) is the instrument for the real judgement.

## Automatic checks (`results.json`)

| | NLLB-200 | Qalb |
|---|---|---|
| Mean time per passage (this PC, GPU shared) | 14 s | 70 s |
| Digits preserved | 100% | 100% |
| Passages with English left in | 0 | 0 |
| Length ratio Urdu/English | 1.02 | 1.02 |

## Legal-accuracy reading per passage

| # | Better | Why |
|---|---|---|
| 1 | NLLB | Qalb: "پی سی او" for PPC (wrong statute), "زندگی بھر کی قید" for the term of art "عمر قید". |
| 2 | NLLB | Both correct; Qalb's "موت آئی" is awkward. |
| 3 | Qalb | "روپے" reads naturally; NLLB transliterates "پی کے آر". |
| 4 | NLLB | Qalb drops "the deceased" and mistranslates "fingerprints" ("دباؤ"). |
| 5 | NLLB | Qalb writes "سٹیشن" for section. |
| 6 | NLLB | Qalb changes the meaning (adds "انصاف کی بنیاد پر"); NLLB literal but faithful. |
| 7 | NLLB | Both weak; NLLB drops "beyond reasonable doubt", Qalb is garbled and says "مجرم" (convict) for "accused". |
| 8 | Qalb | NLLB garbles the section number "423 ((1) ((ب)"; Qalb renders "423(1)(ب)" and "اپیلٹ عدالت" correctly. |
| 9 | Neither | NLLB "مادی" is the wrong sense of "material"; Qalb has a typo and "مجرم" for "accused". |
| 10 | NLLB | Qalb renders "the State" as "حکومت" (government) instead of "ریاست". |

NLLB better on 7, Qalb on 2, neither on 1.

## Conclusion

- Keep NLLB-200 as the translator. It is 5× faster here and more faithful. Qalb's errors are the dangerous kind for
  a legal app: calling the accused a convict, naming the wrong statute, reversing a sentence's meaning.
- Neither is safe unreviewed. NLLB also garbles nested section numbers (#8) and picks wrong word senses (#9).
- A cheap mitigation for both: protect section numbers and statute abbreviations (e.g. `423(1)(b) CrPC`) with
  placeholders before translation and restore them after.
- Qalb remains useful as a reviewer of short fixed UI strings (`unity/Tools/qalb_review_labels.py`), where a
  human makes the final call.
