class StainType {
  final int id;
  final String name;
  final bool requiresDescription;

  const StainType(this.id, this.name, {this.requiresDescription = false});

  factory StainType.fromJson(Map<String, dynamic> json) => StainType(
    json['id'] as int,
    json['name'] as String,
    requiresDescription: json['requires_description'] as bool,
  );
}

// Fallback catalog for the existing order draft form.
const stainTypes = [
  StainType(1, 'Çay'),
  StainType(2, 'Kahve'),
  StainType(3, 'Yağ'),
  StainType(4, 'Yemek'),
  StainType(5, 'Meyve suyu'),
  StainType(6, 'Mürekkep'),
  StainType(7, 'Boya'),
  StainType(8, 'Çamur'),
  StainType(9, 'Sakız'),
  StainType(10, 'Mum'),
  StainType(11, 'Evcil hayvan'),
  StainType(12, 'İdrar'),
  StainType(13, 'Kan'),
  StainType(14, 'Kozmetik'),
  StainType(15, 'Bilinmiyor'),
  StainType(16, 'Diğer', requiresDescription: true),
];

const severityNames = {'light': 'Hafif', 'medium': 'Orta', 'heavy': 'Yoğun'};

class StainDraft {
  final int stainTypeId;
  final String? customTypeName;
  final int quantity;
  final String? severity;
  final String? position;

  StainDraft({
    required this.stainTypeId,
    required this.customTypeName,
    required this.quantity,
    required this.severity,
    required this.position,
  });

  Map<String, dynamic> toJson() => {
    'stain_type_id': stainTypeId,
    'custom_type_name': ?customTypeName,
    'quantity': quantity,
    'severity': ?severity,
    'position_description': ?position,
  };

  String get typeName {
    if (customTypeName != null) return customTypeName!;
    for (final type in stainTypes) {
      if (type.id == stainTypeId) return type.name;
    }
    return 'Leke';
  }

  String get detailText => [
    '$quantity adet',
    if (severity != null) severityNames[severity] ?? severity!,
    ?position,
  ].join('  •  ');
}

class Stain extends StainDraft {
  final int id;

  Stain({
    required this.id,
    required super.stainTypeId,
    required super.customTypeName,
    required super.quantity,
    required super.severity,
    required super.position,
  });

  factory Stain.fromJson(Map<String, dynamic> json) {
    return Stain(
      id: json['id'] as int,
      stainTypeId: json['stain_type_id'] as int,
      customTypeName: json['custom_type_name'] as String?,
      quantity: json['quantity'] as int,
      severity: json['severity'] as String?,
      position: json['position_description'] as String?,
    );
  }
}
