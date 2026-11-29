class OrderPolicies {
  final String termsVersion;
  final String termsText;
  final bool termsAccepted;
  final String photoVersion;
  final String photoText;
  final bool photoAllowed;
  final String aiVersion;
  final String aiText;
  final bool aiAllowed;

  OrderPolicies({
    required this.termsVersion,
    required this.termsText,
    required this.termsAccepted,
    required this.photoVersion,
    required this.photoText,
    required this.photoAllowed,
    required this.aiVersion,
    required this.aiText,
    required this.aiAllowed,
  });

  factory OrderPolicies.fromJson(Map<String, dynamic> json) {
    final terms = json['terms'];
    final photo = json['photo_storage'];
    final ai = json['ai_analysis'];
    return OrderPolicies(
      termsVersion: terms['version'] as String,
      termsText: terms['text'] as String,
      termsAccepted: terms['accepted'] as bool,
      photoVersion: photo['version'] as String,
      photoText: photo['text'] as String,
      photoAllowed: photo['decision'] == 'granted',
      aiVersion: ai['version'] as String,
      aiText: ai['text'] as String,
      aiAllowed: ai['decision'] == 'granted',
    );
  }
}
