import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/domain/law_status.dart';

void main() {
  test('a presumed law is never worded as verified', () {
    final w = lawStatusWording(currency: 'current', reason: 'owner_presumption_in_force');
    expect(w.standing, Standing.presumed);
    expect(w.title, 'Treated as in force');
    expect(w.title.startsWith('In force'), isFalse);
  });

  test('established commencement says when', () {
    final w = lawStatusWording(
        currency: 'current', reason: 'commenced_on_established', commencedOn: '2022-03-01');
    expect(w.standing, Standing.inForce);
    expect(w.detail, contains('2022-03-01'));
  });

  test('a lapsed Ordinance and a dated repeal are not law, with their dates', () {
    expect(
      lawStatusWording(currency: 'not_current', reason: 'ordinance_lapsed', notCurrentFrom: '2002-11-15').detail,
      contains('2002-11-15'),
    );
    final r = lawStatusWording(currency: 'not_current', reason: 'repealed', repealedOn: '2016-08-22');
    expect(r.standing, Standing.notLaw);
    expect(r.detail, 'Repealed with effect from 2016-08-22.');
  });

  test('a law a later law records as expired reads Expired, never Repealed (D-420)', () {
    final e = lawStatusWording(
        currency: 'not_current', reason: 'expired_recorded_by_later_law', notCurrentFrom: '1958-01-25');
    expect(e.standing, Standing.notLaw);
    expect(e.title, 'Expired');
    expect(e.detail, 'A later law records that it expired; it was no longer law by 1958-01-25.');
  });

  test('a repeal the official print notes says so, and the cantonment exception names its Act (D-422)', () {
    final n = lawStatusWording(
        currency: 'not_current', reason: 'repealed_official_print_note', notCurrentFrom: '1963-07-01');
    expect(n.standing, Standing.notLaw);
    expect(n.title, 'Repealed');
    expect(n.detail, 'The official print of this law notes that it was repealed with effect from 1963-07-01.');
    final c = lawStatusWording(
        currency: 'not_current', reason: 'repealed_outside_cantonments_official_print', notCurrentFrom: '1963-07-01');
    expect(c.standing, Standing.notLaw);
    expect(c.title, 'Repealed outside cantonments');
    expect(c.detail, contains('outside cantonment areas with effect from 1963-07-01'));
    expect(c.detail, contains('Cantonments Rent Restriction Act, 1963'));
    final undated = lawStatusWording(currency: 'not_current', reason: 'repealed_official_print_note');
    expect(undated.detail, 'The official print of this law notes that it was repealed.');
  });

  test('a repealed unit is an outcome with a way back to its earlier text', () {
    final s = notServedWording('unit_repealed', from: '2016-01-01', asOf: '2026-11-17');
    expect(s, contains('2016-01-01'));
    expect(s, contains('earlier date'));
  });

  test('a law outside the territory names the territory, not an error', () {
    expect(notServedWording('law_does_not_run_in_territory', asOf: '2026-11-17', territory: 'sindh'),
        'This law does not apply in Sindh.');
  });

  test('printed labels follow the statute', () {
    expect(printedLabel('subsection', '1'), '(1)');
    expect(printedLabel('clause', 'a'), '(a)');
    expect(printedLabel('clause', '(xix)'), '(xix)');
    expect(printedLabel('section', '302'), '302.');
    expect(printedLabel('proviso', 'Provided'), 'Provided');
    expect(printedLabel('section', null), '');
  });
}
