const appointmentTypeNames = {
  'pickup': 'Alım',
  'delivery': 'Teslimat',
  'return': 'Geri teslim',
};

String? bookingTypeFor(String orderStatus) {
  const types = {
    'pending': 'pickup',
    'pickup_scheduled': 'pickup',
    'ready_for_delivery': 'delivery',
    'price_rejected': 'return',
    'return_scheduled': 'return',
  };
  return types[orderStatus];
}

class TimeSlot {
  final int id;
  final String slotType;
  final DateTime startsAt;
  final DateTime endsAt;
  final int remainingCapacity;

  TimeSlot({
    required this.id,
    required this.slotType,
    required this.startsAt,
    required this.endsAt,
    required this.remainingCapacity,
  });

  factory TimeSlot.fromJson(Map<String, dynamic> json) {
    return TimeSlot(
      id: json['id'] as int,
      slotType: json['slot_type'] as String,
      startsAt: DateTime.parse(json['starts_at'] as String).toLocal(), //a real DateTime, we parse it once while reading the json. .toLocal converts servers time to phone's timezone
      endsAt: DateTime.parse(json['ends_at'] as String).toLocal(),
      remainingCapacity: json['remaining_capacity'] as int, //how many more pickups fit in this slot, we don't show it - useful for when we later want to label slots as almost full
    );
  }

  String get dayText {
    const days = [
      'Pzt',
      'Sal',
      'Çar',
      'Per',
      'Cum',
      'Cmt',
      'Paz',
    ]; //listed as lookup tables - you look things up by position number
    const months = [
      'Oca',
      'Şub',
      'Mar',
      'Nis',
      'May',
      'Haz',
      'Tem',
      'Ağu',
      'Eyl',
      'Eki',
      'Kas',
      'Ara',
    ];
    return '${startsAt.day} ${months[startsAt.month - 1]} ${days[startsAt.weekday - 1]}'; //DateTime counts jan = 1 but lists start count from 0 so we subtract
  }

  String get hourText {
    String two(int n) => n.toString().padLeft(2, '0');
    return '${two(startsAt.hour)}:${two(startsAt.minute)}-${two(endsAt.hour)}:${two(endsAt.minute)}';
  }
}

class Appointment {
  //
  final int id;
  final int timeSlotId;
  final String appointmentType;
  final String status;
  final String proposalSource;

  Appointment({
    required this.id,
    required this.timeSlotId,
    required this.appointmentType,
    required this.status,
    required this.proposalSource,
  });

  factory Appointment.fromJson(Map<String, dynamic> json) {
    return Appointment(
      id: json['id'] as int,
      timeSlotId: json['time_slot_id'] as int,
      status: json['status'] as String,
      proposalSource: json['proposal_source'] as String,
      appointmentType: json['appointment_type'] as String,
    );
  }

  bool get isActive =>
      status == 'requested' ||
      status == 'confirmed'; // rejected or cancelled count as old history

  bool get isVendorProposal => //means the company asked, nobody answered yet
      status == 'requested' && proposalSource == 'vendor';

  String get statusText {
    const labels = {
      'requested': 'Onay bekliyor',
      'confirmed': 'Onaylandı',
      'rejected': 'Reddedildi',
      'cancelled': 'İptal edildi',
      'completed': 'Tamamlandı',
    };
    return labels[status] ?? status;
  }

  String get sourceText =>
      proposalSource == 'vendor' ? 'Firma önerisi' : 'Sizin talebiniz';

  String get typeText =>
      appointmentTypeNames[appointmentType] ??
      appointmentType; //customer sees accept/reject
}
