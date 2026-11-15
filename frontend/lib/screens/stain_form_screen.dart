import 'package:material_ui/material_ui.dart';

import '../models/order.dart';
import '../models/stain.dart';
import '../services/api_service.dart';
import '../theme.dart';

class StainFormScreen extends StatefulWidget {
  final OrderItem item;

  const StainFormScreen({super.key, required this.item});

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
  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _customNameController.dispose();
    _positionController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() {
      _saving = true;
      _error = null;
    });

    final customName = _customNameController.text.trim();
    final position = _positionController.text.trim();

    try {
      await api.addStain(
        widget.item.id,
        stainTypeId: _typeId!,
        customTypeName: _typeId == otherStainTypeId ? customName : null,
        quantity: _quantity,
        severity: _severity,
        position: position.isEmpty ? null : position,
      );
      if (!mounted) return;
      Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (e) {
      setState(() => _error = 'Sunucuya baglanilamadi.');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Leke Bildir')),
      body: Form(
        key: _formKey,
        autovalidateMode: AutovalidateMode.onUserInteraction,
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            Text(
              widget.item.name,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 20),
            DropdownButtonFormField<int>(
              initialValue: _typeId,
              decoration: const InputDecoration(labelText: 'Leke turu'),
              items: [
                for (final type in stainTypes)
                  DropdownMenuItem(value: type.id, child: Text(type.name)),
              ],
              onChanged: (value) => setState(() => _typeId = value),
              validator: (value) =>
                  value == null ? 'Bir leke turu secin.' : null,
            ),
            if (_typeId == otherStainTypeId) ...[
              const SizedBox(height: 15),
              TextFormField(
                controller: _customNameController,
                decoration: const InputDecoration(labelText: 'Leke adi'),
                validator: (value) => (value ?? '').trim().isEmpty
                    ? 'Leke adini yazin.'
                    : null,
              ),
            ],
            const SizedBox(height: 20),
            const Text('Kac tane?'),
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
            const Text('Ne kadar belirgin? (istege bagli)'),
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
                    onSelected: (selected) => setState(
                      () => _severity = selected ? entry.key : null,
                    ),
                  ),
              ],
            ),
            const SizedBox(height: 20),
            TextFormField(
              controller: _positionController,
              decoration: const InputDecoration(
                labelText: 'Nerede? (istege bagli)',
                hintText: 'ornek: sol kose',
              ),
            ),
            const SizedBox(height: 15),
            if (_error != null)
              Text(_error!, style: const TextStyle(color: Colors.red)),
            const SizedBox(height: 15),
            FilledButton(
              onPressed: _saving ? null : _save,
              child: _saving
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Kaydet'),
            ),
            const SizedBox(height: 8),
            const Text(
              'Kaydedilen leke bilgisi sonradan degistirilemez.',
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 12, color: Colors.black54),
            ),
          ],
        ),
      ),
    );
  }
}