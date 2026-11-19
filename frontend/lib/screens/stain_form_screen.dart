import 'package:material_ui/material_ui.dart';

import '../models/stain.dart';
import '../theme.dart';

class StainFormScreen extends StatefulWidget {
  final String carpetName;

  const StainFormScreen({super.key, required this.carpetName});

  @override
  State<StainFormScreen> createState() => _StainFormScreenState();
}

class _StainFormScreenState extends State<StainFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _customNameController = TextEditingController();
  final _positionController = TextEditingController();

  int? _typeId;
  int _quantity = 1;
  String? _severity;

  @override
  void dispose() {
    _customNameController.dispose();
    _positionController.dispose();
    super.dispose();
  }

  void _save() {
    if (!_formKey.currentState!.validate()) return;

    final customName = _customNameController.text.trim();
    final position = _positionController.text.trim();

    Navigator.of(context).pop(
      StainDraft(
        stainTypeId: _typeId!,
        customTypeName: _typeId == otherStainTypeId ? customName : null,
        quantity: _quantity,
        severity: _severity,
        position: position.isEmpty ? null : position,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Leke Bildir'),
        bottom: const SheetEdge(),
      ), //widget app bar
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
            DropdownButtonFormField<int>(
              initialValue: _typeId,
              decoration: const InputDecoration(labelText: 'Leke türü'),
              items: [
                for (final type in stainTypes)
                  DropdownMenuItem(value: type.id, child: Text(type.name)),
              ],
              onChanged: (value) => setState(() => _typeId = value),
              validator: (value) =>
                  value == null ? 'Bir leke türü seçin.' : null,
            ),
            if (_typeId == otherStainTypeId) ...[
              const SizedBox(height: 15),
              TextFormField(
                controller: _customNameController,
                decoration: const InputDecoration(labelText: 'Leke adı'),
                validator: (value) =>
                    (value ?? '').trim().isEmpty ? 'Leke adını yazın.' : null,
              ),
            ],
            const SizedBox(height: 20),
            const Text('Kaç tane?'),
            Row(
              children: [
                IconButton(
                  onPressed: _quantity > 1
                      ? () => setState(() => _quantity--)
                      : null,
                  icon: const Icon(Icons.remove_circle_outline),
                ),
                Text('$_quantity', style: const TextStyle(fontSize: 18)),
                IconButton(
                  onPressed: () => setState(() => _quantity++),
                  icon: const Icon(Icons.add_circle_outline),
                ),
              ],
            ),
            const SizedBox(height: 12),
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
                          : AppColors.green,
                    ),
                    selectedColor: AppColors.green,
                    showCheckmark: false,
                    onSelected: (selected) =>
                        setState(() => _severity = selected ? entry.key : null),
                  ),
              ],
            ),
            const SizedBox(height: 20),
            TextFormField(
              controller: _positionController,
              decoration: const InputDecoration(
                labelText: 'Nerede? (isteğe bağlı)',
                hintText: 'örnek: sol köşe',
              ),
            ),
            const SizedBox(height: 30),
            FilledButton(onPressed: _save, child: const Text('Kaydet')),
            const SizedBox(height: 8),
            const Text(
              'Kaydedilen leke bilgisi sonradan değiştirilemez.',
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 12, color: Colors.black54),
            ),
          ],
        ),
      ),
    );
  }
}
