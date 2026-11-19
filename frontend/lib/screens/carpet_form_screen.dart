import 'package:material_ui/material_ui.dart';

import '../theme.dart';
import '../models/carpet.dart';
import '../models/price.dart';
import '../models/quote.dart' show formatNumber;
import '../services/api_service.dart';

class CarpetFormScreen extends StatefulWidget {
  final Carpet? carpet;

  const CarpetFormScreen({super.key, this.carpet});

  @override
  State<CarpetFormScreen> createState() => _CarpetFormScreenState();
}

class _CarpetFormScreenState extends State<CarpetFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _widthController = TextEditingController();
  final _lengthController = TextEditingController();
  final _colorController = TextEditingController();

  List<CarpetType> _types = []; //starts as an empty list, dropdown has no options until loading finishes
  int? _selectedTypeId;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    final carpet = widget.carpet;
    if (carpet != null) {
      _nameController.text = carpet.name;
      _selectedTypeId = carpet.carpetTypeId;
      _widthController.text = _numberText(carpet.widthM);
      _lengthController.text = _numberText(carpet.lengthM);
      _colorController.text = carpet.color ?? '';
    }
    _loadTypes();
  }

  Future<void> _loadTypes() async {
    try {
      final types = await api.getCarpetTypes();
      if (mounted) setState(() => _types = types);
    } catch (e) {
      if (mounted) setState(() => _error = 'Halı türleri yüklenemedi.');
    }
  }

  String _numberText(double? value) => value == null ? '' : formatNumber(value);

  double? _parse(String text) {
    return double.tryParse(
      text.trim().replaceAll(',', '.'),
    ); // turns text into number
  }

  double? get _sqm {
    final width = _parse(_widthController.text);
    final length = _parse(_lengthController.text);
    if (width == null || length == null) return null;
    return width * length;
  }

  String? _validateSize(String? value) {
    final hasWidth = _widthController.text.trim().isNotEmpty;
    final hasLength = _lengthController.text.trim().isNotEmpty;
    // Size is optional: leaving both fields empty is fine.
    if (!hasWidth && !hasLength) return null;
    // If only one is filled, the other is required too.
    if (value == null || value.trim().isEmpty) {
      return 'En ve boy birlikte girilmeli.';
    }
    final number = _parse(value);
    if (number == null || number <= 0) return 'Geçerli bir ölçü girin.';
    return null;
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() {
      _saving = true;
      _error = null;
    });

    try {
      final color = _colorController.text.trim();
      final carpet = widget.carpet;
      final Carpet saved;
      if (carpet == null) {
        saved = await api.createCarpet(
          name: _nameController.text.trim(),
          carpetTypeId: _selectedTypeId,
          widthM: _parse(_widthController.text),
          lenghtM: _parse(_lengthController.text),
          color: color.isEmpty ? null : color,
        );
      } else {
        saved = await api.updateCarpet(
          carpet.id,
          name: _nameController.text.trim(),
          carpetTypeId: _selectedTypeId,
          widthM: _parse(_widthController.text),
          lengthM: _parse(_lengthController.text),
          color: color.isEmpty ? null : color,
        );
      }
      if (!mounted) return;
      Navigator.of(context).pop(saved);
      Navigator.of(context).pop(true);
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (e) {
      setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  void dispose() {
    _nameController.dispose();
    _widthController.dispose();
    _lengthController.dispose();
    _colorController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final sqm = _sqm;

    return Scaffold(
      appBar: AppBar(
        title: Text(widget.carpet == null ? 'Halı Ekle' : 'Halıyı Düzenle'),
        bottom: const SheetEdge(),
      ),
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                TextFormField(
                  controller: _nameController,
                  decoration: const InputDecoration(
                    labelText: 'Halı adı (ör. Salon halısı)',
                    prefixIcon: Icon(Icons.label_outline),
                  ),
                  validator: (value) {
                    if (value == null || value.trim().isEmpty) {
                      return 'Bir isim girin.';
                    }
                    return null;
                  },
                ),
                const SizedBox(height: 16),
                DropdownButtonFormField<int>(
                  key: ValueKey(_types.length),
                  initialValue: _types.any((t) => t.id == _selectedTypeId)
                      ? _selectedTypeId
                      : null,
                  decoration: const InputDecoration(
                    labelText: 'Halı Türü',
                    prefixIcon: Icon(Icons.category_outlined),
                  ),
                  items: [
                    for (final type in _types)
                      DropdownMenuItem(value: type.id, child: Text(type.name)),
                  ],
                  onChanged: (value) {
                    setState(() => _selectedTypeId = value);
                  },
                ),
                const SizedBox(height: 16),
                Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: _widthController,
                        keyboardType: const TextInputType.numberWithOptions(
                          decimal: true,
                        ),
                        decoration: const InputDecoration(labelText: 'En (m)'),
                        validator: _validateSize,
                        onChanged: (_) => setState(() {}),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextFormField(
                        controller: _lengthController,
                        keyboardType: const TextInputType.numberWithOptions(
                          decimal: true,
                        ),
                        decoration: const InputDecoration(labelText: 'Boy (m)'),
                        validator: _validateSize,
                        onChanged: (_) => setState(() {}),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 8),
                Text(
                  sqm == null
                      ? 'Alan: en ve boy girince hesaplanır'
                      : 'Alan: ${sqm.toStringAsFixed(2)} m²',
                  textAlign: TextAlign.center,
                  style: const TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _colorController,
                  decoration: const InputDecoration(
                    labelText: 'Renk (isteğe bağlı)',
                    prefixIcon: Icon(Icons.palette_outlined),
                  ),
                ),
                const SizedBox(height: 16),
                if (_error != null)
                  Text(_error!, style: const TextStyle(color: Colors.red)),

                const SizedBox(height: 16),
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
              ],
            ),
          ),
        ),
      ),
    );
  }
}
