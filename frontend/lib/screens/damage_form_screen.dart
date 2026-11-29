import 'package:material_ui/material_ui.dart';

import '../models/evidence.dart';
import '../models/stain.dart' show severityNames;
import '../widgets/soft.dart';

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
    return Form(
      key: _formKey,
      autovalidateMode: AutovalidateMode.onUserInteraction,
      child: FormPage(
        title: 'Hasar bildir',
        subtitle: widget.carpetName,
        children: [
          LabeledField(
            label: 'Hasar türü',
            child: DropdownButtonFormField<String>(
              initialValue: _type,
              isExpanded: true,
              hint: const Text('Seçin'),
              borderRadius: BorderRadius.circular(18),
              items: [
                for (final entry in damageTypeNames.entries)
                  DropdownMenuItem(value: entry.key, child: Text(entry.value)),
              ],
              onChanged: (value) => setState(() => _type = value),
              validator: (value) =>
                  value == null ? 'Bir hasar türü seçin.' : null,
            ),
          ),
          LabeledField(
            label: 'Açıklama',
            child: TextFormField(
              controller: _descriptionController,
              maxLines: 3,
              validator: (value) => (value ?? '').trim().isEmpty
                  ? 'Hasarı kısaca anlatın.'
                  : null,
            ),
          ),
          LabeledField(
            label: 'Nerede? (isteğe bağlı)',
            child: TextFormField(
              controller: _positionController,
              decoration: const InputDecoration(hintText: 'örnek: sağ kenar'),
            ),
          ),
          LabeledField(
            label: 'Ne kadar belirgin? (isteğe bağlı)',
            child: SoftChoices(
              options: severityNames,
              selected: _severity,
              onChanged: (value) => setState(() => _severity = value),
            ),
          ),
          const SizedBox(height: 24),
          FilledButton(onPressed: _save, child: const Text('Kaydet')),
          const SmallNote('Kaydedilen hasar bilgisi sonradan değiştirilemez.'),
        ],
      ),
    );
  }
}
