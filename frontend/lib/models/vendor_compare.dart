import 'campaign.dart';
import 'quote.dart' show formatPrice, readMoney;

class CompareItem {
  final int vendorId;
  final String companyName;
  final double? rating;
  final int reviewCount;
  final int? serviceDays;
  final double pricePerSqm;
  final double pickupFee;
  final double deliveryFee;
  final double minimumOrder;
  final double total;
  final bool belowMinimum;
  final List<Campaign> campaigns;

  CompareItem({
    required this.vendorId,
    required this.companyName,
    required this.rating,
    required this.reviewCount,
    required this.serviceDays,
    required this.pricePerSqm,
    required this.pickupFee,
    required this.deliveryFee,
    required this.minimumOrder,
    required this.total,
    required this.belowMinimum,
    required this.campaigns,
  });

  factory CompareItem.fromJson(Map<String, dynamic> json) {
    return CompareItem(
      vendorId: json['vendor_id'] as int,
      companyName: json['company_name'] as String,
      rating: (json['average_rating'] as num?)?.toDouble(),
      reviewCount: json['review_count'] as int,
      serviceDays: json['estimated_service_days'] as int?,
      pricePerSqm: readMoney(json['price_per_sqm']),
      pickupFee: readMoney(json['pickup_fee']),
      deliveryFee: readMoney(json['delivery_fee']),
      minimumOrder: readMoney(json['minimum_order_amount']),
      total: readMoney(json['estimated_total_amount']),
      belowMinimum: json['below_minimum'] as bool,
      campaigns: [
        for (final campaign in json['campaigns'] as List)
          if (campaign['campaign_type'] == 'discount')
            Campaign.fromJson(campaign),
      ],
    );
  }

  List<String> get detailLines => [
    'm² fiyatı: ${formatPrice(pricePerSqm)}',
    'Alım + teslimat: ${formatPrice(pickupFee + deliveryFee)}',
    'Teslim süresi: ${serviceDays == null ? '-' : '$serviceDays gün'}',
    'Puan: ${rating == null ? 'yok' : '${rating!.toStringAsFixed(1)} ($reviewCount)'}',
    if (belowMinimum) 'Firmanın asgari tutarı ${formatPrice(minimumOrder)}',
    for (final campaign in campaigns)
      'Kampanya: ${campaign.name} (${campaign.discountText})',
  ];
}

class VendorComparison {
  final List<CompareItem> items;
  final List<int> unavailableIds;

  VendorComparison({required this.items, required this.unavailableIds});

  factory VendorComparison.fromJson(Map<String, dynamic> json) {
    return VendorComparison(
      items: [
        for (final item in json['items'] as List) CompareItem.fromJson(item),
      ],
      unavailableIds: [
        for (final id in json['unavailable_vendor_ids'] as List) id as int,
      ],
    );
  }
}
