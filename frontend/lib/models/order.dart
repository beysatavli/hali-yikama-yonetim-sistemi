const orderStatusNames = {
  //a map used as a lookable table
  'pending': 'Sipariş alındı',
  'pickup_scheduled': 'Teslim alma planlandı',
  'picked_up': 'Halılar teslim alındı',
  'at_facility': 'Tesiste',
  'under_inspection': 'İnceleniyor',
  'awaiting_price_approval': 'Fiyat onayınız bekleniyor',
  'awaiting_payment': 'Fiyat onaylandı. Ödeme bekleniyor',
  'price_rejected': 'Fiyat reddedildi',
  'return_scheduled': 'İade planlandı',
  'returning': 'İade ediliyor',
  'returned': 'İade edildi',
  'paid': 'Ödendi',
  'washing': 'Yıkanıyor',
  'stain_treatment': 'Leke işlemi yapılıyor',
  'washed': 'Yıkandı',
  'drying': 'Kurutuluyor',
  'quality_control': 'Kalite kontrolde',
  'rework': 'Yeniden işlemde',
  'packaged': 'Paketlendi',
  'ready_for_delivery': 'Teslimata hazır',
  'out_for_delivery': 'Dağıtımda',
  'delivered': 'Teslim edildi',
  'cancelled': 'İptal edildi',
};

class OrderItem {
  //stains belong to an order item, not to the order
  final int id;
  final int carpetId;
  final String name;
  final String? trackingCode;
  final bool stainTreatment;

  OrderItem({
    required this.id,
    required this.carpetId,
    required this.name,
    this.trackingCode,
    this.stainTreatment = false,
  });

  factory OrderItem.fromJson(Map<String, dynamic> json) {
    //stain URLs need item IDs
    return OrderItem(
      id: json['id'] as int,
      carpetId: json['carpet_id'] as int,
      name: json['declared_name'] as String,
      trackingCode: json['tracking_code'] as String?,
      stainTreatment: json['stain_treatment_requested'] as bool? ?? false,
    );
  }

  String get trackingQr => 'hali-yikama:order-item:$trackingCode'; // same text the backend puts in the QR label on the carpet

  String get shortCode => trackingCode!
      .split('-')
      .first
      .toUpperCase(); // the first block of the code, easy to read out loud
}

class Order {
  final int id;
  final int vendorId;
  final String status;
  final String createdAt;
  final List<OrderItem> items;

  Order({
    required this.id,
    required this.vendorId,
    required this.status,
    required this.createdAt,
    required this.items,
  });

  factory Order.fromJson(Map<String, dynamic> json) {
    return Order(
      id: json['id'] as int,
      vendorId: json['vendor_id'] as int,
      status: json['status'] as String,
      createdAt: json['created_at'] as String,
      items: (json['items'] as List)
          .map((item) => OrderItem.fromJson(item))
          .toList(),
    );
  }

  int get itemCount => items.length;

  bool get isFinished =>
      const {'delivered', 'cancelled', 'returned'}.contains(status);

  bool get isBeforePickup =>
      const {'pending', 'pickup_scheduled'}.contains(status);

  String? get handoffType =>
      const {'out_for_delivery': 'delivery', 'returning': 'return'}[status];

  String get statusText => orderStatusNames[status] ?? status;
  //if the code isn't in the backend/if it's null just show the raw code so that a missing label never crashes the app

  String get dateText {
    //backend sends 2026-11-10T22:17:41+03:00, we show 10-11-2026 22:17
    final date = DateTime.parse(createdAt).toLocal();
    String two(int n) => n.toString().padLeft(2, '0');
    return '${two(date.day)}-${two(date.month)}-${date.year} ${two(date.hour)}:${two(date.minute)}';
  }
}
