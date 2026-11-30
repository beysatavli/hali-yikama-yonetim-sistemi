class DeliveryQr {
  final String payload;
  final DateTime expiresAt;

  DeliveryQr({required this.payload, required this.expiresAt});

  factory DeliveryQr.fromJson(Map<String, dynamic> json) {
    return DeliveryQr(
      payload: json['qr_payload'] as String,
      expiresAt: DateTime.parse(json['expires_at'] as String),
    );
  }

  int secondsLeft(DateTime now) {
    final seconds = expiresAt.difference(now).inSeconds; //difference gives a duration and .inseconds turns it into a number
    return seconds < 0 ? 0 : seconds;
  }
}
