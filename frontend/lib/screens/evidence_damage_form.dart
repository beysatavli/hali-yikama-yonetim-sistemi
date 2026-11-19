import 'package:material_ui/material_ui.dart';

import '../models/evidence_observation.dart';

class EvidenceDamageForm extends StatefulWidget {
  const EvidenceDamageForm({super.key});

  @override
  State<EvidenceDamageForm> createState() => _EvidenceDamageFormState();
}

class _EvidenceDamageFormState extends State<EvidenceDamageForm> {
  final _form = GlobalKey<FormState>();
  final _description = TextEditingController();
  final _position = TextEditingController();
  String? _type;

  @override
  void dispose() {
    _description.dispose();
    _position.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Hasar bildir')),
    body: Form(
      key: _form,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          DropdownButtonFormField<String>(
            decoration: const InputDecoration(labelText: 'Hasar türü'),
            items: [
              for (final type in evidenceDamageTypes.entries)
                DropdownMenuItem(value: type.key, child: Text(type.value)),
            ],
            onChanged: (value) => _type = value,
            validator: (value) =>
                value == null ? 'Bir hasar türü seçin.' : null,
          ),
          TextFormField(
            controller: _description,
            decoration: const InputDecoration(labelText: 'Hasar açıklaması'),
            maxLength: 4000,
            maxLines: 3,
            validator: (value) =>
                (value ?? '').trim().isEmpty ? 'Hasarı açıklayın.' : null,
          ),
          TextFormField(
            controller: _position,
            decoration: const InputDecoration(
              labelText: 'Konum (isteğe bağlı)',
            ),
            maxLength: 2000,
          ),
          FilledButton(
            onPressed: () {
              if (!_form.currentState!.validate()) return;
              final position = _position.text.trim();
              Navigator.of(context).pop(<String, dynamic>{
                'damage_type': _type,
                'description': _description.text.trim(),
                if (position.isNotEmpty) 'position_description': position,
              });
            },
            child: const Text('Hasarı kaydet'),
          ),
        ],
      ),
    ),
  );
}
