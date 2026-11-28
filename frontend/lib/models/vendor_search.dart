import 'place.dart';
import 'price.dart';
import 'quote.dart' show formatPrice;
import 'vendor.dart';

const vendorSortNames = {
  'recommended': 'Size önerilen',
  'company_name': 'Firma adı',
  'average_rating': 'En yüksek puan',
  'minimum_order_amount': 'En düşük sipariş tutarı',
  'estimated_service_days': 'En hızlı teslim',
  'next_available_pickup': 'En yakın alım',
  'price_per_sqm': 'En düşük m² fiyatı',
};

class VendorFilters {
  String text = '';
  Place? city;
  Place? district;
  CarpetType? carpetType;
  double? maxPrice;
  int? maxDays;
  int? minRating;
  bool onlyAvailable = false;
  String sort = 'recommended';

  Map<String, String> toQuery() {
    // the backend knows prices only for a chosen carpet type
    final hasType = carpetType != null;
    final usedSort =
        (sort == 'price_per_sqm' && !hasType) || sort == 'recommended'
        ? 'company_name'
        : sort;

    return {
      'limit': '100',
      'sort_by': usedSort,
      'sort_order': usedSort == 'average_rating' ? 'desc' : 'asc',
      if (text.trim().isNotEmpty) 'q': text.trim(),
      if (city != null) 'city_id': '${city!.id}',
      if (district != null) 'district_id': '${district!.id}',
      if (hasType) 'carpet_type_id': '${carpetType!.id}',
      if (hasType && maxPrice != null) 'max_price_per_sqm': '$maxPrice',
      if (maxDays != null) 'max_service_days': '$maxDays',
      if (minRating != null) 'min_average_rating': '$minRating',
      if (onlyAvailable) 'available_pickup': 'true',
    };
  }
}

class VendorResult {
  final Vendor vendor;
  final double? pricePerSqm;
  final DateTime? nextPickup;
  final double? rating;
  final int reviewCount;

  VendorResult({
    required this.vendor,
    required this.pricePerSqm,
    required this.nextPickup,
    required this.rating,
    required this.reviewCount,
  });

  factory VendorResult.fromJson(Map<String, dynamic> json) {
    final pickup = json['next_available_pickup'] as String?;
    return VendorResult(
      vendor: Vendor.fromJson(json),
      pricePerSqm: (json['price_per_sqm'] as num?)?.toDouble(),
      nextPickup: pickup == null ? null : DateTime.parse(pickup).toLocal(),
      rating: (json['average_rating'] as num?)?.toDouble(),
      reviewCount: json['review_count'] as int,
    );
  }

  String get detailText {
    final days = vendor.estimatedServiceDays;
    return [
      if (pricePerSqm != null) '${formatPrice(pricePerSqm!)} / m²',
      'Min. ${formatPrice(vendor.minimumOrderAmount)}',
      if (days != null) '$days gün',
    ].join('  •  ');
  }

  String get ratingText => rating == null
      ? 'Henüz değerlendirme yok'
      : '${rating!.toStringAsFixed(1)} ($reviewCount)';

  String get pickupText {
    final pickup = nextPickup;
    if (pickup == null) return 'Uygun alım saati yok';
    String two(int n) => n.toString().padLeft(2, '0');
    return 'İlk alım: ${two(pickup.day)}.${two(pickup.month)} ${two(pickup.hour)}:${two(pickup.minute)}';
  }
}
