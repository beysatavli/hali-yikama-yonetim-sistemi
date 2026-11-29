import 'dart:typed_data';

import 'stain.dart' show severityNames;

const damageTypeNames = {
  'tear': 'Yırtık',
  'unravelling': 'Sökülme',
  'burn': 'Yanık',
  'color_fading': 'Renk solması',
  'fringe_problem': 'Saçak sorunu',
  'deformation': 'Şekil bozukluğu',
  'other': 'Diğer',
};

class CarpetPhoto {
  final int id;
  final String phase;
  final String? caption;
  final String contentPath;

  CarpetPhoto({
    required this.id,
    required this.phase,
    required this.caption,
    required this.contentPath,
  });

  factory CarpetPhoto.fromJson(Map<String, dynamic> json) {
    return CarpetPhoto(
      id: json['id'] as int,
      phase: json['phase'] as String,
      caption: json['caption'] as String?,
      contentPath: json['content_url'] as String,
    );
  }

  String get phaseText {
    const names = {
      'customer': 'Sizin fotoğrafınız',
      'inspection': 'Tesis kontrolü',
      'before': 'Yıkama öncesi',
      'after': 'Yıkama sonrası',
    };
    return names[phase] ?? phase;
  }
}

class DamageDraft {
  final String type;
  final String? severity;
  final String? position;
  final String description;

  DamageDraft({
    required this.type,
    required this.severity,
    required this.position,
    required this.description,
  });

  Map<String, dynamic> toJson() => {
    'damage_type': type,
    'severity': ?severity,
    'position_description': ?position,
    'description': description,
  };

  String get typeName => damageTypeNames[type] ?? type;

  String get detailText => [
    if (severity != null) severityNames[severity] ?? 'Belirsiz',
    ?position,
    description,
  ].join('  •  ');
}

class Damage extends DamageDraft {
  final int id;
  final String source;

  Damage({
    required this.id,
    required this.source,
    required super.type,
    required super.severity,
    required super.position,
    required super.description,
  });

  factory Damage.fromJson(Map<String, dynamic> json) {
    return Damage(
      id: json['id'] as int,
      source: json['source'] as String,
      type: json['damage_type'] as String,
      severity: json['severity'] as String?,
      position: json['position_description'] as String?,
      description: json['description'] as String,
    );
  }

  String get sourceText =>
      source == 'customer' ? 'Siz bildirdiniz' : 'Firma tespit etti';
}

// a stain or a damage, so a photo can be linked to either
class Observation {
  final int id;
  final bool isStain;
  final String label;
  final String source;

  Observation({
    required this.id,
    required this.isStain,
    required this.label,
    required this.source,
  });

  String get sourceText =>
      source == 'customer' ? 'Siz bildirdiniz' : 'Firma tespit etti';
}

class CarpetEvidence {
  final List<CarpetPhoto> photos;
  final List<Damage> damages;
  final List<Observation> observations;
  final List<({int photoId, int? stainId, int? damageId})> links;

  CarpetEvidence({
    required this.photos,
    required this.damages,
    required this.observations,
    required this.links,
  });

  factory CarpetEvidence.fromJson(Map<String, dynamic> json) {
    final damages = (json['damages'] as List)
        .map((damage) => Damage.fromJson(damage))
        .toList();
    return CarpetEvidence(
      photos: (json['photos'] as List)
          .map((photo) => CarpetPhoto.fromJson(photo))
          .toList(),
      damages: damages,
      observations: [
        for (final stain in json['stains'] as List)
          Observation(
            id: stain['id'] as int,
            isStain: true,
            label:
                stain['custom_type_name'] as String? ??
                stain['stain_type_name'] as String? ??
                'Leke',
            source: stain['source'] as String,
          ),
        for (final damage in damages)
          Observation(
            id: damage.id,
            isStain: false,
            label: damage.typeName,
            source: damage.source,
          ),
      ],
      links: [
        for (final link in json['links'] as List)
          (
            photoId: link['photo_id'] as int,
            stainId: link['stain_id'] as int?,
            damageId: link['damage_id'] as int?,
          ),
      ],
    );
  }

  int photoCount(Observation observation) => links
      .where(
        (link) => observation.isStain
            ? link.stainId == observation.id
            : link.damageId == observation.id,
      )
      .length;
}

// the first bytes of a file say what it really is, the name can be wrong
String? imageMimeType(Uint8List bytes) {
  if (bytes.length < 12) return null;
  if (bytes[0] == 0xFF && bytes[1] == 0xD8) return 'image/jpeg';
  if (bytes[0] == 0x89 && bytes[1] == 0x50) return 'image/png';
  if (String.fromCharCodes(bytes.sublist(8, 12)) == 'WEBP') return 'image/webp';
  return null;
}
