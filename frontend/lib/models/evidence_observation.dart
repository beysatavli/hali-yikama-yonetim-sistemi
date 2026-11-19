import 'evidence_photo.dart';

const evidenceDamageTypes = {
  'tear': 'Yırtık',
  'unravelling': 'Sökülme',
  'burn': 'Yanık',
  'color_fading': 'Renk solması',
  'fringe_problem': 'Saçak hasarı',
  'deformation': 'Deformasyon',
  'other': 'Diğer',
};

class EvidenceObservation {
  final int id;
  final String field;
  final String source;
  final int? inspectionId;
  final String label;

  EvidenceObservation._(Map<String, dynamic> json, this.field, String title)
    : id = json['id'] as int,
      source = json['source'] as String,
      inspectionId = json['inspection_id'] as int?,
      label = [
        title,
        json['position_description'] as String?,
        json['description'] as String?,
      ].whereType<String>().where((part) => part.isNotEmpty).join(' · ');

  factory EvidenceObservation.stain(
    Map<String, dynamic> json,
  ) => EvidenceObservation._(
    json,
    'stain_id',
    'Leke · ${json['custom_type_name'] ?? json['stain_type_name'] ?? 'Tür belirtilmedi'} · ${json['quantity']} adet',
  );

  factory EvidenceObservation.damage(Map<String, dynamic> json) =>
      EvidenceObservation._(
        json,
        'damage_id',
        'Hasar · ${evidenceDamageTypes[json['damage_type']] ?? 'Diğer'}',
      );
}

class EvidenceBundle {
  final int itemId;
  final int? inspectionId;
  final List<EvidencePhoto> photos;
  final List<EvidenceObservation> observations;
  final List<Map<String, dynamic>> links;

  EvidenceBundle.fromJson(Map<String, dynamic> json, {required this.itemId})
    : inspectionId = json['inspection_id'] as int?,
      photos = (json['photos'] as List)
          .map((row) => EvidencePhoto.fromJson(row))
          .toList(),
      observations = [
        for (final row in json['stains'] as List)
          EvidenceObservation.stain(row),
        for (final row in json['damages'] as List)
          EvidenceObservation.damage(row),
      ],
      links = (json['links'] as List).cast<Map<String, dynamic>>();

  bool isLinked(EvidenceObservation entry, {int? photoId}) => links.any(
    (link) =>
        (photoId == null || link['photo_id'] == photoId) &&
        link[entry.field] == entry.id,
  );
}
