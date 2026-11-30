class Vendor {
  final int id;
  final String companyName;
  final String? description;
  final String phoneNumber;
  final String? email;
  final double minimumOrderAmount;
  final int? estimatedServiceDays;
  final bool isFeatured;

  Vendor({
    required this.id,
    required this.companyName,
    this.description,
    required this.phoneNumber,
    this.email,
    required this.minimumOrderAmount,
    this.estimatedServiceDays,
    this.isFeatured = false,
  });

  factory Vendor.fromJson(Map<String, dynamic> json) {
    return Vendor(
      id: json['id'] as int,
      companyName: json['company_name'] as String,
      description: json['description'] as String?,
      phoneNumber: json['phone_number'] as String,
      email: json['email'] as String?,
      minimumOrderAmount: (json['minimum_order_amount'] as num)
          .toDouble(), //JSON doesn't seperate int and double
      estimatedServiceDays: json['estimated_service_days'] as int?,
      isFeatured: json['is_featured'] as bool? ?? false,
    );
  }
}

class ServiceArea {
  final String cityName;
  final String districtName;

  ServiceArea({required this.cityName, required this.districtName});

  factory ServiceArea.fromJson(Map<String, dynamic> json) {
    return ServiceArea(
      cityName: json['city_name'] as String,
      districtName: json['district_name'] as String,
    );
  }
}
