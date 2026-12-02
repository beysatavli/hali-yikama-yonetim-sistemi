import 'package:material_ui/material_ui.dart';

import '../models/stain.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/soft.dart';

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

  StainType? _type;
  int _quantity = 1;
  String? _severity;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadTypes();
  }

  Future<void> _loadTypes() async {
    try {
      await api.loadStainTypes();
      if (mounted) setState(() {});
    } catch (e) {
      if (mounted) setState(() => _error = 'Leke türleri yüklenemedi.');
    }
  }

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
        stainTypeId: _type!.id,
        customTypeName: _type!.requiresDescription ? customName : null,
        quantity: _quantity,
        severity: _severity,
        position: position.isEmpty ? null : position,
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Form(
      key: _formKey,
      autovalidateMode: AutovalidateMode.onUserInteraction,
      child: FormPage(
        title: 'Leke bildir',
        subtitle: widget.carpetName,
        children: [
          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: const TextStyle(color: AppColors.error)),
          ],
          LabeledField(
            label: 'Leke türü',
            child: DropdownButtonFormField<StainType>(
              initialValue: _type,
              isExpanded: true,
              hint: const Text('Seçin'),
              borderRadius: BorderRadius.circular(18),
              items: [
                for (final type in stainTypes)
                  DropdownMenuItem(value: type, child: Text(type.name)),
              ],
              onChanged: (value) => setState(() => _type = value),
              validator: (value) =>
                  value == null ? 'Bir leke türü seçin.' : null,
            ),
          ),
          if (_type?.requiresDescription ?? false)
            LabeledField(
              label: 'Leke adı',
              child: TextFormField(
                controller: _customNameController,
                validator: (value) =>
                    (value ?? '').trim().isEmpty ? 'Leke adını yazın.' : null,
              ),
            ),
          const SizedBox(height: 20),
          SoftBox(
            child: Row(
              children: [
                const Expanded(child: Text('Kaç tane?')),
                IconButton(
                  onPressed: _quantity > 1
                      ? () => setState(() => _quantity--)
                      : null,
                  icon: const Icon(Icons.remove_circle_outline),
                ),
                Text('$_quantity', style: serifStyle.copyWith(fontSize: 20)),
                IconButton(
                  onPressed: () => setState(() => _quantity++),
                  icon: const Icon(Icons.add_circle_outline),
                ),
              ],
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
          LabeledField(
            label: 'Nerede? (isteğe bağlı)',
            child: TextFormField(
              controller: _positionController,
              decoration: const InputDecoration(hintText: 'örnek: sol köşe'),
            ),
          ),
          const SizedBox(height: 24),
          FilledButton(onPressed: _save, child: const Text('Kaydet')),
          const SmallNote('Kaydedilen leke bilgisi sonradan değiştirilemez.'),
        ],
      ),
    );
  }
}
