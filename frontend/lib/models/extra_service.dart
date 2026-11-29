import 'quote.dart';

class ExtraService {
  final int id;
  final String name;
  final String pricingUnit;
  final double unitPrice;

  ExtraService({
    required this.id,
    required this.name,
    required this.pricingUnit,
    required this.unitPrice,
  });

  factory ExtraService.fromJson(Map<String, dynamic> json) {
    return ExtraService(
      id: json['extra_service_id'] as int,
      name: json['name'] as String,
      pricingUnit: json['pricing_unit'] as String,
      unitPrice: (json['unit_price'] as num).toDouble(),
    );
  }

  String get priceText {
    const units = {
      'per_sqm': ' / m²',
      'per_carpet': ' / halı',
      'per_stain': ' / leke',
    };
    return '${formatPrice(unitPrice)}${units[pricingUnit] ?? ''}';
  }
}
