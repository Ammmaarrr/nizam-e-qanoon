import 'package:flutter_test/flutter_test.dart';
import 'package:nizam_app/presentation/answer_view.dart';

/// D-417: the app findings of the end-to-end check of 23 Dec 2026 (docs/E2E-CHECK-2026-12-23.md, findings 8 and 11; finding 12 went with the text hearing, D-421).
void main() {
  test('finding 11: the area already asked for is not offered again', () {
    expect(otherAreas('punjab').map((e) => e.key), isNot(contains('punjab')));
    expect(otherAreas('punjab').length, answerTerritories.length - 1);
    expect(otherAreas(null).length, answerTerritories.length);
  });

  test('finding 8: two places\' copies of one section each say whose text they are', () {
    final fed = {'citation': 'PAKISTAN PENAL CODE, 1860, s. 302', 'heading': 'Punishment of qatl-i-amd', 'jurisdiction': 'fed'};
    final pb = {'citation': 'Pakistan Penal Code, s. 302', 'heading': 'Punishment of qatl-i-amd', 'jurisdiction': 'punjab'};
    final other = {'citation': 'PAKISTAN PENAL CODE, 1860, s. 300', 'heading': 'Qatl-e-amd', 'jurisdiction': 'fed'};
    expect(copyPlace(fed, [fed, pb, other]), 'Federal text');
    expect(copyPlace(pb, [fed, pb, other]), "Punjab's own text");
    expect(copyPlace(other, [fed, pb, other]), isNull);           // no copy listed beside it: nothing added
    expect(copyPlace(fed, [fed, other]), isNull);
  });
}
