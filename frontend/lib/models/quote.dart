String formatNumber(double value) {
  if (value == value.roundToDouble()) return value.toInt().toString();
  return value.toString();
}

String formatPrice(double value) {
  if (value == value.roundToDouble()) return '${value.toInt()} TL';
  return '${value.toStringAsFixed(2)} TL';
}

class QuoteItem {
  final String description;
  final String pricingUnit;
  final double quantity;
  final double unitPrice;
  final double lineTotal;

  QuoteItem({
    required this.description,
    required this.pricingUnit,
    required this.quantity,
    required this.unitPrice,
    required this.lineTotal,
  });

  factory QuoteItem.fromJson(Map<String, dynamic> json) {
    return QuoteItem(
      description: json['description'] as String,
      pricingUnit: json['pricing_unit'] as String,
      quantity: (json['quantity'] as num).toDouble(),
      unitPrice: (json['unit_price'] as num).toDouble(),
      lineTotal: (json['line_total'] as num).toDouble(),
    );
  }

  String get amountText {
    const units = {'per_sqm': 'm²', 'per_carpet': 'adet', 'per_stain': 'leke'};
    final unit = units[pricingUnit];
    if (unit == null) return 'Sabit ucret';
    return '${formatNumber(quantity)} $unit x ${formatPrice(unitPrice)}';
  }
}

class Quote {
  final int id;
  final String quoteType;
  final String status;
  final String? note;
  final List<QuoteItem> items;
  final double totalAmount;
  final String? decision;
  final DateTime? expiresAt;

  Quote({
    required this.id,
    required this.quoteType,
    required this.status,
    required this.note,
    required this.items,
    required this.totalAmount,
    required this.decision,
    this.expiresAt,
  });

  factory Quote.fromJson(Map<String, dynamic> json) {
    final decision = json['decision'] as Map<String, dynamic>?;
    return Quote(
      id: json['id'] as int,
      quoteType: json['quote_type'] as String,
      status: json['status'] as String,
      note: json['note'] as String?,
      items: (json['items'] as List)
          .map((item) => QuoteItem.fromJson(item))
          .toList(),
      totalAmount: (json['total_amount'] as num).toDouble(),
      decision: decision?['decision'] as String?,
      expiresAt: json['expires_at'] == null
          ? null
          : DateTime.parse(json['expires_at'] as String),
    );
  }

  bool get isSentFinal => quoteType == 'final' && status == 'sent';

  bool get isExpired =>
      expiresAt != null && !expiresAt!.isAfter(DateTime.now());

  bool get canDecide => isSentFinal && decision == null && !isExpired;
}
