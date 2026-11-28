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
