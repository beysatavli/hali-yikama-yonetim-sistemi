const reminderIntervals = [3, 6, 12, 24];

class MaintenanceReminder {
  final int intervalMonths;
  final DateTime nextAt;
  final bool isActive;

  MaintenanceReminder({
    required this.intervalMonths,
    required this.nextAt,
    required this.isActive,
  });

  factory MaintenanceReminder.fromJson(Map<String, dynamic> json) {
    return MaintenanceReminder(
      intervalMonths: json['interval_months'] as int,
      nextAt: DateTime.parse(json['next_reminder_at'] as String).toLocal(),
      isActive: json['is_active'] as bool,
    );
  }

  String get nextText => '${nextAt.day}.${nextAt.month}.${nextAt.year}';
}
