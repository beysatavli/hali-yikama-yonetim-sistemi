import 'dart:typed_data';

import 'package:image_picker/image_picker.dart';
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
  final Map<String, int> _criteria = {};
  final List<Uint8List> _photos = [];

  @override
  void dispose() {
    _textController.dispose();
    super.dispose();
  }

  Future<void> _pickPhotos() async {
    try {
      final files = await ImagePicker().pickMultiImage(
        maxWidth: 1920,
        maxHeight: 1920,
        imageQuality: 85,
      );
      final picked = [
        for (final file in files.take(5 - _photos.length))
          await file.readAsBytes(),
      ];
      if (mounted) setState(() => _photos.addAll(picked));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Galeri açılamadı.')));
    }
  }

  void _send() {
    final text = _textController.text.trim();
    Navigator.of(context).pop(
      ReviewDraft(
        rating: _rating,
        text: text.isEmpty ? null : text,
        criteria: Map.of(_criteria),
        photos: List.of(_photos),
      ),
    );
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
        const SectionHeading('Ayrıntılı puan (isteğe bağlı)'),
        const SizedBox(height: 8),
        SoftBox(
          child: Column(
            children: [
              for (final entry in reviewCriterionNames.entries)
                Padding(
                  padding: const EdgeInsets.symmetric(vertical: 8),
                  child: Row(
                    children: [
                      Expanded(child: Text(entry.value)),
                      StarRow(
                        rating: _criteria[entry.key] ?? 0,
                        size: 28,
                        onChanged: (rating) =>
                            setState(() => _criteria[entry.key] = rating),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
        const SectionHeading('Fotoğraflar (isteğe bağlı)'),
        const SizedBox(height: 8),
        Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (var i = 0; i < _photos.length; i++)
              Stack(
                children: [
                  ClipRRect(
                    borderRadius: BorderRadius.circular(12),
                    child: Image.memory(
                      _photos[i],
                      width: 80,
                      height: 80,
                      fit: BoxFit.cover,
                    ),
                  ),
                  Positioned(
                    top: 4,
                    right: 4,
                    child: GestureDetector(
                      onTap: () => setState(() => _photos.removeAt(i)),
                      child: const CircleAvatar(
                        radius: 12,
                        backgroundColor: Colors.black54,
                        child: Icon(Icons.close, size: 14, color: Colors.white),
                      ),
                    ),
                  ),
                ],
              ),
            if (_photos.length < 5)
              Material(
                color: Colors.white,
                borderRadius: BorderRadius.circular(12),
                child: InkWell(
                  borderRadius: BorderRadius.circular(12),
                  onTap: _pickPhotos,
                  child: const SizedBox(
                    width: 80,
                    height: 80,
                    child: Icon(Icons.add_a_photo_outlined),
                  ),
                ),
              ),
          ],
        ),
        const SmallNote(
          'En fazla 5 fotoğraf. Fotoğraflar yorumunuzla birlikte herkese açık görünür.',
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
