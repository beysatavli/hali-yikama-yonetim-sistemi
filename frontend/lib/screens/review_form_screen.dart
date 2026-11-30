import 'package:material_ui/material_ui.dart';

import '../models/feedback.dart';
import '../theme.dart';
import '../widgets/star_row.dart';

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
    return Scaffold(
      appBar: AppBar(
        title: const Text('Firmayı Değerlendir'),
        bottom: const SheetEdge(),
      ),
      body: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          const Text('Puanınız', textAlign: TextAlign.center),
          const SizedBox(height: 8),
          Center(
            child: StarRow(
              rating: _rating,
              size: 44,
              onChanged: (rating) => setState(() => _rating = rating),
            ),
          ),
          const SizedBox(height: 24),
          TextField(
            controller: _textController,
            decoration: const InputDecoration(
              labelText: 'Yorumunuz (isteğe bağlı)',
            ),
            maxLines: 4,
            maxLength: 2000,
          ),
          const SizedBox(height: 16),
          FilledButton(
            onPressed: _rating == 0 ? null : _send,
            child: const Text('Gönder'),
          ),
          const SizedBox(height: 8),
          const Text(
            'Yorumunuz firmanın sayfasında adınız olmadan görünür ve sonradan değiştirilemez.',
            textAlign: TextAlign.center,
            style: TextStyle(fontSize: 12, color: Colors.black54),
          ),
        ],
      ),
    );
  }
}
