import 'package:material_ui/material_ui.dart';

import '../models/feedback.dart';
import '../theme.dart';

class ComplaintFormScreen extends StatefulWidget {
  const ComplaintFormScreen({super.key});

  @override
  State<ComplaintFormScreen> createState() => _ComplaintFormScreenState();
}

class _ComplaintFormScreenState extends State<ComplaintFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _descriptionController = TextEditingController();
  String? _category;

  @override
  void dispose() {
    _descriptionController.dispose();
    super.dispose();
  }

  void _send() {
    if (!_formKey.currentState!.validate()) return;
    Navigator.of(context).pop(
      ComplaintDraft(
        category: _category!,
        description: _descriptionController.text.trim(),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Şikâyet Oluştur'),
        bottom: const SheetEdge(),
      ),
      body: Form(
        key: _formKey,
        autovalidateMode: AutovalidateMode.onUserInteraction,
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            DropdownButtonFormField<String>(
              initialValue: _category,
              decoration: const InputDecoration(labelText: 'Konu'),
              items: [
                for (final entry in complaintCategoryNames.entries)
                  DropdownMenuItem(value: entry.key, child: Text(entry.value)),
              ],
              onChanged: (value) => setState(() => _category = value),
              validator: (value) => value == null ? 'Bir konu seçin.' : null,
            ),
            const SizedBox(height: 16),
            TextFormField(
              controller: _descriptionController,
              decoration: const InputDecoration(labelText: 'Açıklama'),
              maxLines: 5,
              maxLength: 2000,
              validator: (value) => (value ?? '').trim().isEmpty
                  ? 'Sorunu kısaca anlatın.'
                  : null,
            ),
            const SizedBox(height: 16),
            FilledButton(onPressed: _send, child: const Text('Gönder')),
          ],
        ),
      ),
    );
  }
}
