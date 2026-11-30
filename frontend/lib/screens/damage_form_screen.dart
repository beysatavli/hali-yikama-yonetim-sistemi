import 'package:material_ui/material_ui.dart';

import '../models/evidence.dart';
import '../models/stain.dart' show severityNames;
import '../theme.dart';

class DamageFormScreen extends StatefulWidget {
  final String carpetName;

  const DamageFormScreen({super.key, required this.carpetName});

  @override
  State<DamageFormScreen> createState() => _DamageFormScreenState();
}

class _DamageFormScreenState extends State<DamageFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _descriptionController = TextEditingController();
  final _positionController = TextEditingController();

  String? _type;
  String? _severity;

  @override
  void dispose() {
    _descriptionController.dispose();
    _positionController.dispose();
    super.dispose();
  }

  void _save() {
    if (!_formKey.currentState!.validate()) return;

    final position = _positionController.text.trim();
    Navigator.of(context).pop(
      DamageDraft(
        type: _type!,
        severity: _severity,
        position: position.isEmpty ? null : position,
        description: _descriptionController.text.trim(),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Hasar Bildir'),
        bottom: const SheetEdge(),
      ),
      body: Form(
        key: _formKey,
        autovalidateMode: AutovalidateMode.onUserInteraction,
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            Text(
              widget.carpetName,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 20),
            DropdownButtonFormField<String>(
              initialValue: _type,
              decoration: const InputDecoration(labelText: 'Hasar türü'),
              items: [
                for (final entry in damageTypeNames.entries)
                  DropdownMenuItem(value: entry.key, child: Text(entry.value)),
              ],
              onChanged: (value) => setState(() => _type = value),
              validator: (value) =>
                  value == null ? 'Bir hasar türü seçin.' : null,
            ),
            const SizedBox(height: 16),
            TextFormField(
              controller: _descriptionController,
              decoration: const InputDecoration(labelText: 'Açıklama'),
              maxLines: 3,
              validator: (value) => (value ?? '').trim().isEmpty
                  ? 'Hasarı kısaca anlatın.'
                  : null,
            ),
            const SizedBox(height: 16),
            TextFormField(
              controller: _positionController,
              decoration: const InputDecoration(
                labelText: 'Nerede? (isteğe bağlı)',
                hintText: 'örnek: sağ kenar',
              ),
            ),
            const SizedBox(height: 20),
            const Text('Ne kadar belirgin? (isteğe bağlı)'),
            const SizedBox(height: 8),
            Wrap(
              spacing: 8,
              children: [
                for (final entry in severityNames.entries)
                  ChoiceChip(
                    label: Text(entry.value),
                    selected: _severity == entry.key,
                    labelStyle: TextStyle(
                      color: _severity == entry.key
                          ? Colors.white
                          : AppColors.selected,
                    ),
                    selectedColor: AppColors.selected,
                    showCheckmark: false,
                    onSelected: (selected) =>
                        setState(() => _severity = selected ? entry.key : null),
                  ),
              ],
            ),
            const SizedBox(height: 30),
            FilledButton(onPressed: _save, child: const Text('Kaydet')),
            const SizedBox(height: 8),
            const Text(
              'Kaydedilen hasar bilgisi sonradan değiştirilemez.',
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 12, color: Colors.black54),
            ),
          ],
        ),
      ),
    );
  }
}
