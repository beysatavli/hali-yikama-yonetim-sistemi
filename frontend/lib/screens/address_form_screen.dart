import 'package:material_ui/material_ui.dart';

import '../models/address.dart';
import '../models/place.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/soft.dart';

class AddressFormScreen extends StatefulWidget {
  final Address? address;

  const AddressFormScreen({super.key, this.address});

  @override
  State<AddressFormScreen> createState() => _AddressFormScreenState();
}

class _AddressFormScreenState extends State<AddressFormScreen> {
  final _formKey = GlobalKey<FormState>();
  late final _titleController = TextEditingController(
    text: widget.address?.title,
  );
  late final _nameController = TextEditingController(
    text: widget.address?.recipientName ?? api.currentUser?.fullName,
  );
  late final _phoneController = TextEditingController(
    text: widget.address?.recipientPhone ?? api.currentUser?.phoneNumber,
  );
  late final _neighborhoodController = TextEditingController(
    text: widget.address?.neighborhood,
  );
  late final _lineController = TextEditingController(
    text: widget.address?.addressLine,
  );
  late final _directionsController = TextEditingController(
    text: widget.address?.directions,
  );

  List<Place> _cities = [];
  List<Place> _districts = [];
  late int? _cityId = widget.address?.cityId;
  late int? _districtId = widget.address?.districtId;
  late bool _isDefault = widget.address?.isDefault ?? false;
  bool _loading = true;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadPlaces();
  }

  @override
  void dispose() {
    _titleController.dispose();
    _nameController.dispose();
    _phoneController.dispose();
    _neighborhoodController.dispose();
    _lineController.dispose();
    _directionsController.dispose();
    super.dispose();
  }

  Future<void> _loadPlaces() async {
    try {
      final cities = await api.getCities();
      final cityId = _cityId;
      final districts = cityId == null
          ? <Place>[]
          : await api.getDistricts(cityId);
      if (mounted) {
        setState(() {
          _cities = cities;
          _districts = districts;
          _loading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = 'İl ve ilçeler yüklenemedi.';
          _loading = false;
        });
      }
    }
  }

  Future<void> _selectCity(int? cityId) async {
    setState(() {
      _cityId = cityId;
      _districtId = null;
      _districts = [];
    });
    if (cityId == null) return;
    try {
      final districts = await api.getDistricts(cityId);
      if (mounted) setState(() => _districts = districts);
    } catch (e) {
      if (mounted) setState(() => _error = 'İlçeler yüklenemedi.');
    }
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });

    final directions = _directionsController.text.trim();
    try {
      final address = await api.saveAddress({
        'title': _titleController.text.trim(),
        'recipient_name': _nameController.text.trim(),
        'recipient_phone': _phoneController.text.replaceAll(' ', ''),
        'district_id': _districtId,
        'neighborhood': _neighborhoodController.text.trim(),
        'address_line': _lineController.text.trim(),
        'directions': directions.isEmpty ? null : directions,
        'is_default': _isDefault,
      }, id: widget.address?.id);
      if (mounted) Navigator.of(context).pop(address);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  String? Function(String?) _atLeast(int length) =>
      (value) => (value ?? '').trim().length < length
      ? 'En az $length karakter girin.'
      : null;

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: const PlainAppBar(),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
              keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
              child: FlatFields(
                child: Form(
                  key: _formKey,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.stretch,
                    children: [
                      ScreenTitle(
                        widget.address == null
                            ? 'Yeni adres'
                            : 'Adresi düzenle',
                      ),
                      const SizedBox(height: 8),
                      _buildField(
                        _titleController,
                        'Adres adı',
                        _atLeast(1),
                        hint: 'ör. Ev, İş',
                      ),
                      const SectionHeading('Teslim alacak kişi'),
                      _buildField(_nameController, 'Ad soyad', _atLeast(2)),
                      _buildField(
                        _phoneController,
                        'Telefon',
                        (value) =>
                            RegExp(r'^\d{10,11}$')
                                .hasMatch((value ?? '').replaceAll(' ', ''))
                            ? null
                            : 'Geçerli bir telefon numarası girin.',
                        keyboardType: TextInputType.phone,
                      ),
                      const SectionHeading('Konum'),
                      Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Expanded(
                            child: _buildPlaces(
                              'İl',
                              _cities,
                              _cityId,
                              _selectCity,
                            ),
                          ),
                          const SizedBox(width: 12),
                          Expanded(
                            child: _buildPlaces(
                              'İlçe',
                              _districts,
                              _districtId,
                              (id) => setState(() => _districtId = id),
                              key: ValueKey(_cityId),
                            ),
                          ),
                        ],
                      ),
                      _buildField(
                        _neighborhoodController,
                        'Mahalle',
                        _atLeast(1),
                      ),
                      _buildField(
                        _lineController,
                        'Açık adres',
                        _atLeast(5),
                        hint: 'Sokak, no, daire',
                      ),
                      _buildField(
                        _directionsController,
                        'Tarif (isteğe bağlı)',
                        null,
                      ),
                      const SizedBox(height: 24),
                      SoftBox(
                        child: SwitchListTile(
                          contentPadding: EdgeInsets.zero,
                          title: const Text('Varsayılan adres'),
                          value: _isDefault,
                          onChanged: (value) =>
                              setState(() => _isDefault = value),
                        ),
                      ),
                      if (_error != null) ...[
                        const SizedBox(height: 12),
                        Text(
                          _error!,
                          style: const TextStyle(color: AppColors.error),
                        ),
                      ],
                      const SizedBox(height: 24),
                      FilledButton(
                        onPressed: _saving ? null : _save,
                        child: const Text('Kaydet'),
                      ),
                    ],
                  ),
                ),
              ),
            ),
    );
  }

  Widget _buildField(
    TextEditingController controller,
    String label,
    String? Function(String?)? validator, {
    String? hint,
    TextInputType? keyboardType,
  }) {
    return LabeledField(
      label: label,
      child: TextFormField(
        controller: controller,
        keyboardType: keyboardType,
        decoration: InputDecoration(hintText: hint),
        validator: validator,
      ),
    );
  }

  Widget _buildPlaces(
    String label,
    List<Place> places,
    int? selectedId,
    ValueChanged<int?> onChanged, {
    Key? key,
  }) {
    return LabeledField(
      label: label,
      child: DropdownButtonFormField<int>(
        key: key,
        initialValue: selectedId,
        isExpanded: true,
        hint: const Text('Seçin'),
        borderRadius: BorderRadius.circular(18),
        items: [
          for (final place in places)
            DropdownMenuItem(value: place.id, child: Text(place.name)),
        ],
        onChanged: onChanged,
        validator: (value) => value == null ? '$label seçin.' : null,
      ),
    );
  }
}
