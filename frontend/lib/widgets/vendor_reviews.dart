import 'package:material_ui/material_ui.dart';

import '../models/feedback.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'star_row.dart';
import 'soft.dart';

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

  Future<void> _report(int reviewId) async {
    final controller = TextEditingController();
    final reason = await showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Değerlendirmeyi bildir'),
        content: TextField(
          controller: controller,
          autofocus: true,
          maxLines: 3,
          decoration: const InputDecoration(
            hintText: 'Bu yorum neden uygunsuz?',
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Vazgeç'),
          ),
          TextButton(
            onPressed: () =>
                Navigator.pop(dialogContext, controller.text.trim()),
            child: const Text('Gönder'),
          ),
        ],
      ),
    );
    controller.dispose();
    if (reason == null || reason.isEmpty || !mounted) return;

    var message = 'Bildiriminiz yöneticilere iletildi.';
    try {
      await api.reportReview(widget.vendorId, reviewId, reason);
    } on ApiException catch (e) {
      message = e.message;
    } catch (e) {
      message = 'Sunucuya bağlanılamadı.';
    }
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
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
                const Text('Değerlendirmeler', style: headingStyle),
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
                        if (review.id != null)
                          IconButton(
                            onPressed: () => _report(review.id!),
                            icon: const Icon(Icons.flag_outlined, size: 20),
                            tooltip: 'Bildir',
                            color: Colors.black45,
                            visualDensity: VisualDensity.compact,
                          ),
                      ],
                    ),
                    if (review.criteria.isNotEmpty) ...[
                      const SizedBox(height: 4),
                      Text(
                        review.criteriaText,
                        style: const TextStyle(
                          fontSize: 12,
                          color: Colors.black54,
                        ),
                      ),
                    ],
                    if (review.text != null) ...[
                      const SizedBox(height: 4),
                      Text(review.text!),
                    ],
                    if (review.photoIds.isNotEmpty) ...[
                      const SizedBox(height: 8),
                      Wrap(
                        spacing: 8,
                        runSpacing: 8,
                        children: [
                          for (final id in review.photoIds)
                            ClipRRect(
                              borderRadius: BorderRadius.circular(8),
                              child: Image.network(
                                api.reviewPhotoUrl(id),
                                width: 64,
                                height: 64,
                                fit: BoxFit.cover,
                              ),
                            ),
                        ],
                      ),
                    ],
                    if (review.reply != null) ...[
                      const SizedBox(height: 8),
                      Container(
                        width: double.infinity,
                        padding: const EdgeInsets.all(10),
                        decoration: BoxDecoration(
                          color: AppColors.pageBackground,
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
                                color: AppColors.tag,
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
