import 'package:material_ui/material_ui.dart';

import '../models/feedback.dart';
import '../widgets/soft.dart';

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
    return Form(
      key: _formKey,
      autovalidateMode: AutovalidateMode.onUserInteraction,
      child: FormPage(
        title: 'Şikâyet oluştur',
        children: [
          LabeledField(
            label: 'Konu',
            child: DropdownButtonFormField<String>(
              initialValue: _category,
              isExpanded: true,
              hint: const Text('Seçin'),
              borderRadius: BorderRadius.circular(18),
              items: [
                for (final entry in complaintCategoryNames.entries)
                  DropdownMenuItem(value: entry.key, child: Text(entry.value)),
              ],
              onChanged: (value) => setState(() => _category = value),
              validator: (value) => value == null ? 'Bir konu seçin.' : null,
            ),
          ),
          LabeledField(
            label: 'Açıklama',
            child: TextFormField(
              controller: _descriptionController,
              maxLines: 5,
              maxLength: 2000,
              validator: (value) => (value ?? '').trim().isEmpty
                  ? 'Sorunu kısaca anlatın.'
                  : null,
            ),
          ),
          const SizedBox(height: 16),
          FilledButton(onPressed: _send, child: const Text('Gönder')),
        ],
      ),
    );
  }
}
