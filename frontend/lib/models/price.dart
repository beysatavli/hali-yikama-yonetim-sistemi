class CarpetType {
  final int id;
  final String name;
  final String? code;

  CarpetType({required this.id, required this.name, this.code});

  factory CarpetType.fromJson(Map<String, dynamic> json) {
    return CarpetType(
      id: json['id'] as int,
      name: json['name'] as String,
      code: json['code'] as String?,
    );
  }
}

class VendorPrice {
  final int carpetTypeId;
  final double pricePerSqm;

  VendorPrice({required this.carpetTypeId, required this.pricePerSqm});

  factory VendorPrice.fromJson(Map<String, dynamic> json) {
    return VendorPrice(
      carpetTypeId: json['carpet_type_id'] as int,
      pricePerSqm: (json['price_per_sqm'] as num).toDouble(),
    );
  }
}
