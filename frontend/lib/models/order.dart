class CustomerOrder {
  final int id;
  final int vendorId;
  final String status;
  final List<String> carpets;
  CustomerOrder({
    required this.id,
    required this.vendorId,
    required this.status,
    required this.carpets,
  });
  factory CustomerOrder.fromJson(Map<String, dynamic> json) => CustomerOrder(
    id: json['id'] as int,
    vendorId: json['vendor_id'] as int,
    status: json['status'] as String,
    carpets: (json['items'] as List)
        .map((item) => item['declared_name'] as String)
        .toList(),
  );
}

class PickupSlot {
  final int id;
  final DateTime startsAt;
  final DateTime endsAt;
  PickupSlot({required this.id, required this.startsAt, required this.endsAt});
  factory PickupSlot.fromJson(Map<String, dynamic> json) => PickupSlot(
    id: json['id'] as int,
    startsAt: DateTime.parse(json['starts_at'] as String),
    endsAt: DateTime.parse(json['ends_at'] as String),
  );
  String get label {
    final start = startsAt.toLocal();
    final end = endsAt.toLocal();
    String pad(int value) => value.toString().padLeft(2, '0');
    return '${pad(start.day)}.${pad(start.month)}.${start.year} · ${pad(start.hour)}:${pad(start.minute)}–${pad(end.hour)}:${pad(end.minute)}';
  }
}

class CustomerAppointment {
  final int id;
  final String status;
  final String source;
  CustomerAppointment({
    required this.id,
    required this.status,
    required this.source,
  });
  factory CustomerAppointment.fromJson(Map<String, dynamic> json) =>
      CustomerAppointment(
        id: json['id'] as int,
        status: json['status'] as String,
        source: json['proposal_source'] as String,
      );
  bool get isOpen => ['requested', 'confirmed', 'completed'].contains(status);
}

String orderStatusLabel(String status) =>
    const {
      'pending': 'Talebiniz alındı',
      'pickup_scheduled': 'Alım randevunuz planlandı',
      'picked_up': 'Halılarınız teslim alındı',
      'at_facility': 'Halılarınız tesise ulaştı',
      'under_inspection': 'Fiziksel kontrol yapılıyor',
      'awaiting_price_approval': 'Fiyat onayınız bekleniyor',
      'awaiting_payment': 'Ödeme bekleniyor',
      'cancelled': 'İptal edildi',
      'requested': 'Firma onayı bekleniyor',
      'confirmed': 'Randevu onaylandı',
      'rejected': 'Randevu reddedildi',
      'completed': 'Tamamlandı',
    }[status] ??
    status;
