class Place {
  final int id;
  final String name;

  Place({required this.id, required this.name});

  factory Place.fromJson(Map<String, dynamic> json) {
    return Place(id: json['id'] as int, name: json['name'] as String);
  }
}
