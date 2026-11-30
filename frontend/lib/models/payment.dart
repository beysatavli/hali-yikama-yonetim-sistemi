import 'dart:math';

import 'quote.dart' show formatPrice, readMoney;

const paymentStatusNames = {
  'pending': 'Ödeme bekleniyor',
  'processing': 'Ödeme işleniyor',
  'succeeded': 'Ödendi',
  'failed': 'Ödeme başarısız',
  'cancelled': 'Ödeme iptal edildi',
};

class Payment {
  final double amount;
  final String status;
  final DateTime? paidAt;

  Payment({required this.amount, required this.status, required this.paidAt});

  factory Payment.fromJson(Map<String, dynamic> json) {
    final paidAt = json['paid_at'] as String?;
    return Payment(
      amount: readMoney(json['amount']),
      status: json['status'] as String,
      paidAt: paidAt == null ? null : DateTime.parse(paidAt).toLocal(),
    );
  }

  bool get isPaid => status == 'succeeded';

  String get statusText => paymentStatusNames[status] ?? status;

  String get detailText {
    final date = paidAt;
    if (date == null) return formatPrice(amount);
    return '${formatPrice(amount)}  •  ${date.day}.${date.month}.${date.year}';
  }
}

String newRequestKey() {
  final random = Random.secure();
  final bytes = [for (var i = 0; i < 16; i++) random.nextInt(256)];
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  final hex = [for (final byte in bytes) byte.toRadixString(16).padLeft(2, '0')]
      .join();
  return '${hex.substring(0, 8)}-${hex.substring(8, 12)}-'
      '${hex.substring(12, 16)}-${hex.substring(16, 20)}-${hex.substring(20)}';
}
