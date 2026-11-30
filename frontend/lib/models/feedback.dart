import 'dart:typed_data';

const reviewCriterionNames = {
  'cleaning_quality': 'Temizlik',
  'stain_removal': 'Leke çıkarma',
  'staff': 'Personel',
  'on_time_delivery': 'Zamanında teslim',
  'price_performance': 'Fiyat / performans',
};

const complaintCategoryNames = {
  'cleaning_quality': 'Temizlik kalitesi',
  'carpet_damage': 'Halıda hasar',
  'missing_item': 'Eksik halı',
  'late_delivery': 'Geç teslimat',
  'pricing': 'Fiyat',
  'staff_behavior': 'Personel davranışı',
  'other': 'Diğer',
};

class Review {
  final int? id;
  final int rating;
  final String? text;
  final DateTime createdAt;
  final String? reply;
  final Map<String, int> criteria;
  final List<int> photoIds;

  Review({
    this.id,
    required this.rating,
    required this.text,
    required this.createdAt,
    required this.reply,
    this.criteria = const {},
    this.photoIds = const [],
  });

  factory Review.fromJson(Map<String, dynamic> json) {
    return Review(
      id: json['id'] as int?,
      rating: json['rating'] as int,
      text: json['review_text'] as String?,
      createdAt: DateTime.parse(json['created_at'] as String).toLocal(),
      reply: (json['reply'] as Map<String, dynamic>?)?['body'] as String?,
      criteria: {
        for (final item in json['criterion_ratings'] as List? ?? [])
          item['criterion'] as String: item['rating'] as int,
      },
      photoIds: [
        for (final photo in json['photos'] as List? ?? []) photo['id'] as int,
      ],
    );
  }

  String get dateText =>
      '${createdAt.day}.${createdAt.month}.${createdAt.year}';

  String get criteriaText => [
    for (final entry in criteria.entries)
      '${reviewCriterionNames[entry.key] ?? entry.key} ${entry.value}/5',
  ].join('  •  ');
}

double? averageRating(List<Review> reviews) {
  if (reviews.isEmpty) return null;
  final sum = reviews.fold(0, (total, review) => total + review.rating);
  return sum / reviews.length;
}

class ReviewDraft {
  final int rating;
  final String? text;
  final Map<String, int> criteria;
  final List<Uint8List> photos;

  ReviewDraft({
    required this.rating,
    required this.text,
    this.criteria = const {},
    this.photos = const [],
  });

  Map<String, dynamic> toJson() => {
    'rating': rating,
    'review_text': ?text,
    'criterion_ratings': [
      for (final entry in criteria.entries)
        {'criterion': entry.key, 'rating': entry.value},
    ],
  };
}

class ComplaintDraft {
  final String category;
  final String description;

  ComplaintDraft({required this.category, required this.description});

  Map<String, dynamic> toJson() => {
    'category': category,
    'description': description,
  };

  String get categoryText => complaintCategoryNames[category] ?? category;
}

class Complaint extends ComplaintDraft {
  final int id;
  final String status;
  final String? resolution;

  Complaint({
    required this.id,
    required this.status,
    required this.resolution,
    required super.category,
    required super.description,
  });

  factory Complaint.fromJson(Map<String, dynamic> json) {
    return Complaint(
      id: json['id'] as int,
      status: json['status'] as String,
      resolution: json['resolution'] as String?,
      category: json['category'] as String,
      description: json['description'] as String,
    );
  }

  String get statusText {
    const names = {
      'open': 'Alındı',
      'under_review': 'İnceleniyor',
      'resolved': 'Çözüldü',
      'rejected': 'Reddedildi',
    };
    return names[status] ?? status;
  }
}
