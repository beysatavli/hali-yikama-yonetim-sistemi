import 'package:material_ui/material_ui.dart';

import '../models/feedback.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'star_row.dart';

class VendorReviews extends StatefulWidget {
  final int vendorId;

  const VendorReviews({super.key, required this.vendorId});

  @override
  State<VendorReviews> createState() => _VendorReviewsState();
}

class _VendorReviewsState extends State<VendorReviews> {
  late Future<List<Review>> _reviewsFuture;

  @override
  void initState() {
    super.initState();
    _reviewsFuture = api.getReviews(widget.vendorId);
  }

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: FutureBuilder<List<Review>>(
          future: _reviewsFuture,
          builder: (context, snapshot) {
            final reviews = snapshot.data;
            return Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                const Text(
                  'Değerlendirmeler',
                  style: TextStyle(
                    fontSize: 18,
                    fontWeight: FontWeight.bold,
                    color: AppColors.green,
                  ),
                ),
                const SizedBox(height: 8),
                if (snapshot.hasError)
                  const Text('Değerlendirmeler yüklenemedi.')
                else if (reviews == null)
                  const Text('Yükleniyor...')
                else if (reviews.isEmpty)
                  const Text('Henüz değerlendirme yok.')
                else ...[
                  Text(
                    '${averageRating(reviews)!.toStringAsFixed(1)} / 5  •  ${reviews.length} değerlendirme',
                    style: const TextStyle(fontWeight: FontWeight.w600),
                  ),
                  for (final review in reviews.take(10)) ...[
                    const Divider(height: 24),
                    Row(
                      children: [
                        StarRow(rating: review.rating),
                        const Spacer(),
                        Text(
                          review.dateText,
                          style: const TextStyle(color: Colors.black54),
                        ),
                      ],
                    ),
                    if (review.text != null) ...[
                      const SizedBox(height: 4),
                      Text(review.text!),
                    ],
                    if (review.reply != null) ...[
                      const SizedBox(height: 8),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: AppColors.green.withValues(alpha: 0.08),
                          borderRadius: BorderRadius.circular(8),
                        ),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            const Text(
                              'Firmanın yanıtı',
                              style: TextStyle(
                                fontSize: 12,
                                fontWeight: FontWeight.bold,
                                color: AppColors.green,
                              ),
                            ),
                            const SizedBox(height: 2),
                            Text(review.reply!),
                          ],
                        ),
                      ),
                    ],
                  ],
                ],
              ],
            );
          },
        ),
      ),
    );
  }
}
