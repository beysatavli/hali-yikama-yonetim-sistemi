class Vendor {
  final int id;
  final String companyName;
  final String? description;
  final String phoneNumber;
  final double minimumOrderAmount;
  final int? estimatedServiceDays;

  Vendor({
    required this.id,
    required this.companyName,
    this.description,
    required this.phoneNumber,
    required this.minimumOrderAmount,
    this.estimatedServiceDays,
  });

  factory Vendor.fromJson(Map<String, dynamic> json) {
    return Vendor(
      id: json['id'] as int,
      companyName: json['company_name'] as String,
      description: json['description'] as String?,
      phoneNumber: json['phone_number'] as String,
      minimumOrderAmount: (json['minimum_order_amount'] as num)
          .toDouble(), //JSON doesn't seperate int and double
      estimatedServiceDays: json['estimated_service_days'] as int?,
    );
  }
}
