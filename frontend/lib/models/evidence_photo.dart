class EvidencePhoto {
  final int id;
  final String name;
  final String? caption;
  final String phase;
  final int? inspectionId;

  EvidencePhoto.fromJson(Map<String, dynamic> json)
    : id = json['id'] as int,
      name = json['original_name'] as String,
      caption = json['caption'] as String?,
      phase = json['phase'] as String,
      inspectionId = json['inspection_id'] as int?;

  String get label => caption?.isNotEmpty == true ? caption! : name;

  String get source => switch (phase) {
    'customer' => 'Müşteri',
    'inspection' => 'Fiziksel kontrol',
    'before' => 'İşlem öncesi',
    'after' => 'İşlem sonrası',
    _ => 'Fotoğraf',
  };
}
