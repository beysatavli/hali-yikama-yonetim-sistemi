import 'quote.dart' show formatNumber, formatPrice, readMoney;

class Campaign {
  final int id;
  final String name;
  final String? description;
  final bool isPercentage;
  final double value;
  final double minimumOrder;
  final DateTime endsAt;

  Campaign({
    required this.id,
    required this.name,
    required this.description,
    required this.isPercentage,
    required this.value,
    required this.minimumOrder,
    required this.endsAt,
  });

  factory Campaign.fromJson(Map<String, dynamic> json) {
    return Campaign(
      id: json['id'] as int,
      name: json['name'] as String,
      description: json['description'] as String?,
      isPercentage: json['discount_type'] == 'percentage',
      value: readMoney(json['discount_value']),
      minimumOrder: readMoney(json['minimum_order_amount']),
      endsAt: DateTime.parse(json['ends_at'] as String).toLocal(),
    );
  }

  String get discountText => isPercentage
      ? '%${formatNumber(value)} indirim'
      : '${formatPrice(value)} indirim';

  String get conditionText {
    final minimum = minimumOrder > 0
        ? 'En az ${formatPrice(minimumOrder)}  •  '
        : '';
    return '${minimum}Son gün ${endsAt.day}.${endsAt.month}.${endsAt.year}';
  }
}

class CampaignChoice {
  final int? id;
  final String? code;

  CampaignChoice({this.id, this.code});

  Map<String, dynamic> toJson() => {'campaign_id': ?id, 'campaign_code': ?code};
}

class CampaignPreview {
  final double baseAmount;
  final double discountAmount;
  final double totalAmount;
  final Object expectedTotal;

  CampaignPreview({
    required this.baseAmount,
    required this.discountAmount,
    required this.totalAmount,
    required this.expectedTotal,
  });

  factory CampaignPreview.fromJson(Map<String, dynamic> json) {
    return CampaignPreview(
      baseAmount: readMoney(json['base_amount']),
      discountAmount: readMoney(json['discount_amount']),
      totalAmount: readMoney(json['projected_total_amount']),
      expectedTotal: json['projected_total_amount'] as Object,
    );
  }

  Map<String, dynamic> acceptJson(CampaignChoice choice) => {
    ...choice.toJson(),
    'expected_total_amount': expectedTotal,
  };
}
