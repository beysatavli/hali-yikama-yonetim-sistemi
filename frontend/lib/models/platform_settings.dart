class PlatformSettings {
  final String supportPhone;
  final String supportEmail;
  final bool maintenance;

  PlatformSettings({
    required this.supportPhone,
    required this.supportEmail,
    required this.maintenance,
  });

  factory PlatformSettings.fromJson(Map<String, dynamic> json) {
    return PlatformSettings(
      supportPhone: json['support_phone'] as String? ?? '',
      supportEmail: json['support_email'] as String? ?? '',
      maintenance: json['maintenance_mode'] as bool? ?? false,
    );
  }
}
