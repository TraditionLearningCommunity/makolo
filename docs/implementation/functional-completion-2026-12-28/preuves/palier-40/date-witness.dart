void main() {
  final original = DateTime.utc(2026, 11, 4, 9);
  final driftRoundTrip = DateTime.fromMillisecondsSinceEpoch(
    (original.millisecondsSinceEpoch ~/ 1000) * 1000,
  );
  final differentRoot = driftRoundTrip.add(const Duration(seconds: 1));
  if (original == driftRoundTrip ||
      !original.isAtSameMomentAs(driftRoundTrip) ||
      original.isAtSameMomentAs(differentRoot)) {
    throw StateError('Unexpected date identity');
  }
  print('PASS: strict DateTime equality rejects UTC vs local; exact instant accepts same root, rejects root +1s');
}
