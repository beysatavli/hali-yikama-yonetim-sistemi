class Carpet {
  final int id;
  final String name;
  final int? carpetTypeId;
  final double? widthM;
  final double? lengthM;
  final double? sqm;
  final String? color;

  Carpet({
    required this.id,
    required this.name,
    this.carpetTypeId,
    this.widthM,
    this.lengthM,
    this.sqm,
    this.color,
  });

  factory Carpet.fromJson(Map<String, dynamic> json) {
    return Carpet(
      id: json['id'] as int,
      name: json['name'] as String,
      carpetTypeId: json['carpet_type_id'] as int?, //optional
      widthM: (json['width_m'] as num?)?.toDouble(), //optional, null aware call
      lengthM: (json['length_m'] as num?)
          ?.toDouble(), //optional, null aware call
      sqm: (json['sqm'] as num?)?.toDouble(), //optional, null aware call
      color: json['color'] as String?, //optional
    );
  }

  bool get canBeOrdered => carpetTypeId != null && sqm != null;
}
