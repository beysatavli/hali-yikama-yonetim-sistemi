import 'package:material_ui/material_ui.dart';

import '../theme.dart';
import '../models/carpet.dart';
import '../models/price.dart';
import '../models/quote.dart' show formatNumber;
import '../services/api_service.dart';
import '../widgets/soft.dart';
import 'carpet_ai_screen.dart';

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

  Future<void> _save({bool withPhoto = false}) async {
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
      if (withPhoto) {
        final filled = await Navigator.of(context).push<Carpet>(
          MaterialPageRoute(builder: (_) => CarpetAiScreen(carpet: saved)),
        );
        if (!mounted) return;
        Navigator.of(context).pop(filled ?? saved);
        return;
      }
      Navigator.of(context).pop(saved);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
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
      appBar: const PlainAppBar(),
      body: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
        keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
        child: FlatFields(
          child: Form(
            key: _formKey,
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                ScreenTitle(
                  widget.carpet == null ? 'Yeni halı' : 'Halıyı düzenle',
                ),
                const SizedBox(height: 20),
                const NumberedHeading(1, 'Halı Bilgileri'),
                if (widget.carpet == null) ...[
                  const SizedBox(height: 14),
                  DashedBox(
                    onTap: _saving ? null : () => _save(withPhoto: true),
                    child: Column(
                      children: [
                        const Icon(
                          Icons.photo_camera_outlined,
                          size: 30,
                          color: AppColors.deep,
                        ),
                        const SizedBox(height: 8),
                        Text(
                          'Halı Fotoğrafı Ekle',
                          style: headingStyle.copyWith(
                            fontSize: 16,
                            fontWeight: FontWeight.bold,
                            color: AppColors.deep,
                          ),
                        ),
                        const SizedBox(height: 2),
                        const Text(
                          'Adı yazın, türünü ve lekeleri yapay zekâ doldursun',
                          textAlign: TextAlign.center,
                          style: TextStyle(fontSize: 12, color: Colors.black54),
                        ),
                      ],
                    ),
                  ),
                ],
                LabeledField(
                  label: 'Halı adı',
                  child: TextFormField(
                    controller: _nameController,
                    decoration: const InputDecoration(
                      hintText: 'ör. Salon halısı',
                    ),
                    validator: (value) {
                      if (value == null || value.trim().isEmpty) {
                        return 'Bir isim girin.';
                      }
                      return null;
                    },
                  ),
                ),
                LabeledField(
                  label: 'Halı türü',
                  child: DropdownButtonFormField<int>(
                    key: ValueKey(_types.length),
                    initialValue: _types.any((t) => t.id == _selectedTypeId)
                        ? _selectedTypeId
                        : null,
                    hint: const Text('Seçin'),
                    borderRadius: BorderRadius.circular(18),
                    items: [
                      for (final type in _types)
                        DropdownMenuItem(
                          value: type.id,
                          child: Text(type.name),
                        ),
                    ],
                    onChanged: (value) {
                      setState(() => _selectedTypeId = value);
                    },
                  ),
                ),
                LabeledField(
                  label: 'Renk (isteğe bağlı)',
                  child: TextFormField(controller: _colorController),
                ),
                const SizedBox(height: 24),
                Text.rich(
                  TextSpan(
                    children: [
                      TextSpan(
                        text: 'Halı Ölçüleri ',
                        style: headingStyle.copyWith(
                          fontSize: 16,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      const TextSpan(
                        text: '(isteğe bağlı)',
                        style: TextStyle(fontSize: 14, color: Colors.black54),
                      ),
                    ],
                  ),
                ),
                const SizedBox(height: 4),
                Row(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Expanded(
                      child: LabeledField(
                        label: 'En (m)',
                        child: TextFormField(
                          key: const Key('width'),
                          controller: _widthController,
                          keyboardType: const TextInputType.numberWithOptions(
                            decimal: true,
                          ),
                          decoration: const InputDecoration(hintText: '0,00'),
                          validator: _validateSize,
                          onChanged: (_) => setState(() {}),
                        ),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: LabeledField(
                        label: 'Boy (m)',
                        child: TextFormField(
                          key: const Key('length'),
                          controller: _lengthController,
                          keyboardType: const TextInputType.numberWithOptions(
                            decimal: true,
                          ),
                          decoration: const InputDecoration(hintText: '0,00'),
                          validator: _validateSize,
                          onChanged: (_) => setState(() {}),
                        ),
                      ),
                    ),
                  ],
                ),
                Padding(
                  padding: const EdgeInsets.fromLTRB(6, 12, 6, 0),
                  child: Text(
                    sqm == null
                        ? 'Alan: – m²'
                        : 'Alan: ${sqm.toStringAsFixed(2)} m²',
                    style: headingStyle.copyWith(fontSize: 18),
                  ),
                ),
                if (_error != null) ...[
                  const SizedBox(height: 12),
                  Text(_error!, style: const TextStyle(color: AppColors.error)),
                ],
                const SizedBox(height: 24),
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
