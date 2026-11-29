class AppNotification {
  final int id;
  final int? orderId;
  final String type;
  final String title;
  final String message;
  final bool isRead;
  final DateTime createdAt;

  AppNotification({
    required this.id,
    required this.orderId,
    required this.type,
    required this.title,
    required this.message,
    required this.isRead,
    required this.createdAt,
  });

  factory AppNotification.fromJson(Map<String, dynamic> json) {
    return AppNotification(
      id: json['id'] as int,
      orderId: json['order_id'] as int?,
      type: json['notification_type'] as String,
      title: json['title'] as String,
      message: json['message'] as String,
      isRead: json['is_read'] as bool,
      createdAt: DateTime.parse(json['created_at'] as String).toLocal(),
    );
  }

  String agoText(DateTime now) {
    final passed = now.difference(createdAt);
    if (passed.inMinutes < 1) return 'Az önce';
    if (passed.inHours < 1) return '${passed.inMinutes} dk önce';
    if (passed.inDays < 1) return '${passed.inHours} saat önce';
    return '${passed.inDays} gün önce';
  }
}
