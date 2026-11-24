class OrderPolicies {
  final String termsVersion;
  final String termsText;
  final bool termsAccepted;
  final String photoVersion;
  final String photoText;
  final bool photoAllowed;

  OrderPolicies({
    required this.termsVersion,
    required this.termsText,
    required this.termsAccepted,
    required this.photoVersion,
    required this.photoText,
    required this.photoAllowed,
  });

  factory OrderPolicies.fromJson(Map<String, dynamic> json) {
    final terms = json['terms'];
    final photo = json['photo_storage'];
    return OrderPolicies(
      termsVersion: terms['version'] as String,
      termsText: terms['text'] as String,
      termsAccepted: terms['accepted'] as bool,
      photoVersion: photo['version'] as String,
      photoText: photo['text'] as String,
      photoAllowed: photo['decision'] == 'granted',
    );
  }
}
