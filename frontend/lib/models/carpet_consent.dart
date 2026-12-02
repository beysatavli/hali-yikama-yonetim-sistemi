class CarpetConsent {
  final String version;
  final String text;
  final bool granted;

  CarpetConsent({
    required this.version,
    required this.text,
    required this.granted,
  });

  factory CarpetConsent.fromJson(Map<String, dynamic> json) {
    return CarpetConsent(
      version: json['consent_version'] as String,
      text: json['consent_text'] as String,
      granted: json['decision'] == 'granted',
    );
  }
}
