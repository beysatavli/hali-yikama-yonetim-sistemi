import 'package:material_ui/material_ui.dart';

import '../models/address.dart';
import '../models/place.dart';
import '../services/api_service.dart';
import '../theme.dart';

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
      appBar: AppBar(
        title: Text(widget.address == null ? 'Yeni Adres' : 'Adresi Düzenle'),
        bottom: const SheetEdge(),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : SingleChildScrollView(
              padding: const EdgeInsets.all(24),
              child: Form(
                key: _formKey,
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    _buildField(
                      _titleController,
                      'Adres adı (Ev, İş...)',
                      _atLeast(1),
                    ),
                    _buildField(
                      _nameController,
                      'Teslim alacak kişi',
                      _atLeast(2),
                    ),
                    _buildField(
                      _phoneController,
                      'Telefon',
                      (value) =>
                          RegExp(r'^\d{10,11}$')
                              .hasMatch((value ?? '').replaceAll(' ', ''))
                          ? null
                          : 'Geçerli bir telefon numarası girin.',
                    ),
                    _buildPlaces('İl', _cities, _cityId, _selectCity),
                    _buildPlaces(
                      'İlçe',
                      _districts,
                      _districtId,
                      (id) => setState(() => _districtId = id),
                      key: ValueKey(_cityId),
                    ),
                    _buildField(
                      _neighborhoodController,
                      'Mahalle',
                      _atLeast(1),
                    ),
                    _buildField(
                      _lineController,
                      'Açık adres (sokak, no, daire)',
                      _atLeast(5),
                    ),
                    _buildField(
                      _directionsController,
                      'Tarif (isteğe bağlı)',
                      null,
                    ),
                    SwitchListTile(
                      contentPadding: EdgeInsets.zero,
                      title: const Text('Varsayılan adres'),
                      value: _isDefault,
                      onChanged: (value) => setState(() => _isDefault = value),
                    ),
                    if (_error != null)
                      Text(_error!, style: const TextStyle(color: Colors.red)),
                    const SizedBox(height: 16),
                    FilledButton(
                      onPressed: _saving ? null : _save,
                      child: const Text('Kaydet'),
                    ),
                  ],
                ),
              ),
            ),
    );
  }

  Widget _buildField(
    TextEditingController controller,
    String label,
    String? Function(String?)? validator,
  ) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: TextFormField(
        controller: controller,
        decoration: InputDecoration(labelText: label),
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
    return Padding(
      padding: const EdgeInsets.only(bottom: 16),
      child: DropdownButtonFormField<int>(
        key: key,
        initialValue: selectedId,
        isExpanded: true,
        decoration: InputDecoration(labelText: label),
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
