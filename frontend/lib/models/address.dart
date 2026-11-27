class Address {
  final int id;
  final String title;
  final String recipientName;
  final String recipientPhone;
  final int cityId;
  final String cityName;
  final int districtId;
  final String districtName;
  final String neighborhood;
  final String addressLine;
  final String? directions;
  final bool isDefault;

  Address({
    required this.id,
    required this.title,
    required this.recipientName,
    required this.recipientPhone,
    required this.cityId,
    required this.cityName,
    required this.districtId,
    required this.districtName,
    required this.neighborhood,
    required this.addressLine,
    required this.directions,
    required this.isDefault,
  });

  factory Address.fromJson(Map<String, dynamic> json) {
    return Address(
      id: json['id'] as int,
      title: json['title'] as String,
      recipientName: json['recipient_name'] as String,
      recipientPhone: json['recipient_phone'] as String,
      cityId: json['city_id'] as int,
      cityName: json['city_name'] as String,
      districtId: json['district_id'] as int,
      districtName: json['district_name'] as String,
      neighborhood: json['neighborhood'] as String,
      addressLine: json['address_line'] as String,
      directions: json['directions'] as String?,
      isDefault: json['is_default'] as bool,
    );
  }

  // an order keeps its own copy of the address
  Map<String, dynamic> toOrderJson() => {
    //order doesn't point to the saved address, it copies it (so that deleting an address doesn't affect old orders)
    'recipient_name': recipientName,
    'recipient_phone': recipientPhone,
    'city_name': cityName,
    'district_name': districtName,
    'neighborhood': neighborhood,
    'address_line': addressLine,
    'directions': ?directions,
  };

  String get fullText =>
      '$neighborhood, $addressLine\n$districtName / $cityName';
}
