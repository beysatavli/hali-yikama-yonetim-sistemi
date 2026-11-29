import 'package:material_ui/material_ui.dart';

import '../models/feedback.dart';
import '../widgets/star_row.dart';
import '../widgets/soft.dart';

class ReviewFormScreen extends StatefulWidget {
  const ReviewFormScreen({super.key});

  @override
  State<ReviewFormScreen> createState() => _ReviewFormScreenState();
}

class _ReviewFormScreenState extends State<ReviewFormScreen> {
  final _textController = TextEditingController();
  int _rating = 0;

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  void _send() {
    final text = _textController.text.trim();
    Navigator.of(context)
        .pop(ReviewDraft(rating: _rating, text: text.isEmpty ? null : text));
  }

  @override
  Widget build(BuildContext context) {
    return FormPage(
      title: 'Firmayı değerlendir',
      children: [
        const SizedBox(height: 16),
        SoftBox(
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 16),
            child: Column(
              children: [
                const Text('Puanınız'),
                const SizedBox(height: 8),
                StarRow(
                  rating: _rating,
                  size: 44,
                  onChanged: (rating) => setState(() => _rating = rating),
                ),
              ],
            ),
          ),
        ),
        LabeledField(
          label: 'Yorumunuz (isteğe bağlı)',
          child: TextField(
            controller: _textController,
            maxLines: 4,
            maxLength: 2000,
          ),
        ),
        const SizedBox(height: 16),
        FilledButton(
          onPressed: _rating == 0 ? null : _send,
          child: const Text('Gönder'),
        ),
        const SmallNote(
          'Yorumunuz firmanın sayfasında adınız olmadan görünür ve sonradan değiştirilemez.',
        ),
      ],
    );
  }
}
