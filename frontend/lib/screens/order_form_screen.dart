import 'dart:convert';

import 'package:material_ui/material_ui.dart';

import '../theme.dart';
import '../models/appointment.dart';
import '../models/carpet.dart';
import '../models/estimate.dart';
import '../models/extra_service.dart';
import '../models/place.dart';
import '../models/quote.dart' show formatPrice;
import '../models/stain.dart';
import '../models/vendor.dart';
import '../services/api_service.dart';
import '../widgets/estimate_card.dart';
import '../widgets/slot_picker.dart';
import 'stain_form_screen.dart';

class OrderFormScreen extends StatefulWidget {
  final Vendor vendor;

  const OrderFormScreen({super.key, required this.vendor});

  @override
  State<OrderFormScreen> createState() => _OrderFormScreenState();
}

class _OrderFormScreenState extends State<OrderFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _neighborhoodController = TextEditingController();
  final _addressController = TextEditingController();
  final _noteController = TextEditingController();

  List<Carpet> _carpets = [];
  final Set<int> _selectedIds = {};
  final Map<int, List<StainDraft>> _stainDrafts = {};
  final Map<int, Set<int>> _extrasByCarpet = {};
  List<ExtraService> _extraServices = [];
  Set<int> _pricedTypeIds = {};
  List<Place> _cities = [];
  List<Place> _districts = [];
  Place? _city;
  Place? _district;
  PriceEstimate? _estimate;
  String? _estimatedBody;
  int? _estimatedSlotId;
  List<TimeSlot> _slots = [];
  int? _selectedSlotId;
  bool _loading = true;
  bool _sending = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    try {
      final carpets = await api.getMyCarpets();
      final slots = await api.getTimeSlots(widget.vendor.id, type: 'pickup');
      final extras = await api.getExtraServices(widget.vendor.id);
      final cities = await api.getCities();
      final prices = await api.getVendorPrices(widget.vendor.id);
      if (mounted) {
        setState(() {
          _carpets = carpets;
          _slots = slots;
          _extraServices = extras;
          _cities = cities;
          _pricedTypeIds = {for (final price in prices) price.carpetTypeId};
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = 'Bilgiler yüklenemedi.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  String? _required(String? value, int minLength) {
    if (value == null || value.trim().length < minLength) {
      return 'En az $minLength karakter girin.';
    }
    return null;
  }

  Future<void> _selectCity(Place? city) async {
    setState(() {
      _city = city;
      _district = null;
      _districts = [];
      _error = null;
    });
    if (city == null) return;
    try {
      final districts = await api.getDistricts(city.id);
      if (mounted && identical(_city, city)) {
        setState(() => _districts = districts);
      }
    } catch (e) {
      if (mounted && identical(_city, city)) {
        setState(() => _error = 'İlçeler yüklenemedi.');
      }
    }
  }

  String? _carpetProblem(Carpet carpet) {
    if (!carpet.canBeOrdered) {
      return 'Tür veya ölçü eksik. Halılarım\'dan düzenleyin.';
    }
    if (!_pricedTypeIds.contains(carpet.carpetTypeId)) {
      return 'Bu firma, bu halı tipi için hizmet vermemektedir.';
    }
    return null;
  }

  List<Carpet> get _selectedCarpets =>
      _carpets.where((carpet) => _selectedIds.contains(carpet.id)).toList();

  Map<String, dynamic> _buildOrderBody() {
    final user = api.currentUser!;
    final note = _noteController.text.trim();
    final address = {
      'recipient_name': user.fullName,
      'recipient_phone': user.phoneNumber,
      'city_name': _city?.name ?? '',
      'district_name': _district?.name ?? '',
      'neighborhood': _neighborhoodController.text.trim(),
      'address_line': _addressController.text.trim(),
    };
    return {
      'vendor_id': widget.vendor.id,
      'pickup_district_id': _district?.id,
      'delivery_district_id': _district?.id,
      if (note.isNotEmpty) 'customer_note': note,
      'pickup_address': address,
      'delivery_address': address,
      'items': [
        for (final carpet in _selectedCarpets)
          {
            'carpet_id': carpet.id,
            'extra_services': [
              for (final id in _extrasByCarpet[carpet.id] ?? <int>{})
                {'extra_service_id': id},
            ],
            'stains': [
              for (final stain in _stainDrafts[carpet.id] ?? <StainDraft>[])
                stain.toJson(),
            ],
          },
      ],
    };
  }

  bool get _estimateIsCurrent =>
      _estimate != null &&
      _selectedSlotId == _estimatedSlotId &&
      jsonEncode(_buildOrderBody()) == _estimatedBody;

  bool _checkForm() {
    if (!_formKey.currentState!.validate()) return false;
    if (_selectedIds.isEmpty) {
      setState(() => _error = 'En az bir halı seçin.');
      return false;
    }
    if (_selectedSlotId == null) {
      setState(() => _error = 'Bir alım saati seçin.');
      return false;
    }
    return true;
  }

  Future<void> _calculate() async {
    if (!_checkForm()) return;
    setState(() {
      _sending = true;
      _error = null;
    });

    final body = _buildOrderBody();
    final slotId = _selectedSlotId;
    try {
      final estimate = await api.previewOrder(body);
      if (!mounted) return;
      setState(() {
        _estimate = estimate;
        _estimatedBody = jsonEncode(body);
        _estimatedSlotId = slotId;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _send() async {
    if (!_checkForm() || !_estimateIsCurrent) return;
    final slotId = _selectedSlotId!;
    setState(() {
      _sending = true;
      _error = null;
    });

    try {
      final order = await api.createOrderWithEstimate(
        _buildOrderBody(),
        _estimate!.token,
      );
      var message = 'Siparişiniz alındı! Saat talebiniz firmaya iletildi.';
      try {
        await api.bookAppointment(order.id, slotId, 'pickup');
      } catch (e) {
        message = 'Siparişiniz alındı ama saat kaydedilemedi. Sipariş detayından tekrar seçin.';
      }

      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(message)));
      Navigator.of(context).pop();
    } on ApiException catch (e) {
      if (!mounted) return;
      setState(() {
        _error = '${e.message} Fiyatı tekrar hesaplayın.';
        _estimate = null;
      });
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _addStainDraft(Carpet carpet) async {
    final stain = await Navigator.of(context).push<StainDraft>(
      MaterialPageRoute(
        builder: (_) => StainFormScreen(carpetName: carpet.name),
      ),
    );
    if (!mounted || stain == null) return;
    setState(() => _stainDrafts.putIfAbsent(carpet.id, () => []).add(stain));
  }

  Widget _buildExtraServices(Carpet carpet) {
    final chosen = _extrasByCarpet[carpet.id] ?? <int>{};
    return Padding(
      padding: const EdgeInsets.only(left: 16),
      child: Wrap(
        spacing: 8,
        runSpacing: 4,
        children: [
          for (final service in _extraServices)
            FilterChip(
              label: Text('${service.name} (${service.priceText})'),
              selected: chosen.contains(service.id),
              onSelected: (selected) => setState(() {
                final set = _extrasByCarpet.putIfAbsent(carpet.id, () => {});
                if (selected) {
                  set.add(service.id);
                } else {
                  set.remove(service.id);
                }
              }),
            ),
        ],
      ),
    );
  }

  Widget _buildStainDrafts(Carpet carpet) {
    final drafts = _stainDrafts[carpet.id] ?? [];
    return Padding(
      padding: const EdgeInsets.only(left: 16, bottom: 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          for (final stain in drafts)
            Row(
              children: [
                Expanded(
                  child: Text(
                    '${stain.typeName}  •  ${stain.detailText}',
                    style: const TextStyle(fontSize: 13),
                  ),
                ),
                IconButton(
                  onPressed: () => setState(() => drafts.remove(stain)),
                  icon: const Icon(Icons.close, size: 18),
                ),
              ],
            ),
          TextButton.icon(
            onPressed: _sending ? null : () => _addStainDraft(carpet),
            icon: const Icon(Icons.add),
            label: const Text('Leke ekle'),
          ),
        ],
      ),
    );
  }

  @override
  void dispose() {
    _neighborhoodController.dispose();
    _addressController.dispose();
    _noteController.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Sipariş Ver'),
        bottom: const SheetEdge(),
      ), //widget app bar
      body: SafeArea(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: Form(
            key: _formKey,
            onChanged: () => setState(() {}),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Text(
                  widget.vendor.companyName,
                  style: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.bold,
                  ),
                ),
                const SizedBox(height: 16),
                const Text(
                  'Yıkanacak halılar',
                  style: TextStyle(fontWeight: FontWeight.bold),
                ),
                if (_loading)
                  const Padding(
                    padding: EdgeInsets.all(16),
                    child: Center(child: CircularProgressIndicator()),
                  )
                else if (_carpets.isEmpty)
                  const Padding(
                    padding: EdgeInsets.symmetric(vertical: 12),
                    child: Text('Önce Halılarım sekmesinden halı ekleyin.'),
                  )
                else
                  for (final carpet in _carpets) ...[
                    CheckboxListTile(
                      contentPadding: EdgeInsets.zero,
                      title: Text(carpet.name),
                      subtitle: Text(
                        _carpetProblem(carpet) ??
                            '${carpet.sqm!.toStringAsFixed(2)} m²',
                      ),
                      value: _selectedIds.contains(carpet.id),
                      onChanged: _carpetProblem(carpet) != null
                          ? null
                          : (checked) {
                              setState(() {
                                if (checked == true) {
                                  _selectedIds.add(carpet.id);
                                } else {
                                  _selectedIds.remove(carpet.id);
                                }
                              });
                            },
                    ),
                    if (_selectedIds.contains(carpet.id)) ...[
                      _buildExtraServices(carpet),
                      _buildStainDrafts(carpet),
                    ],
                  ],
                const SizedBox(height: 16),
                const Text(
                  'Alım saati',
                  style: TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 8),
                if (!_loading)
                  SlotPicker(
                    slots: _slots,
                    selectedId: _selectedSlotId,
                    onSelected: (id) => setState(() => _selectedSlotId = id),
                  ),
                const SizedBox(height: 16),
                const Text(
                  'Adres (teslim alma ve teslim etme)',
                  style: TextStyle(fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 12),
                DropdownButtonFormField<Place>(
                  initialValue: _city,
                  decoration: const InputDecoration(labelText: 'İl'),
                  items: [
                    for (final city in _cities)
                      DropdownMenuItem(value: city, child: Text(city.name)),
                  ],
                  onChanged: _selectCity,
                  validator: (value) => value == null ? 'Bir il seçin.' : null,
                ),
                const SizedBox(height: 16),
                DropdownButtonFormField<Place>(
                  key: ValueKey(_city?.id),
                  initialValue: _district,
                  decoration: const InputDecoration(labelText: 'İlçe'),
                  items: [
                    for (final district in _districts)
                      DropdownMenuItem(
                        value: district,
                        child: Text(district.name),
                      ),
                  ],
                  onChanged: (district) => setState(() => _district = district),
                  validator: (value) =>
                      value == null ? 'Bir ilçe seçin.' : null,
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _neighborhoodController,
                  decoration: const InputDecoration(labelText: 'Mahalle'),
                  validator: (value) => _required(value, 1),
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _addressController,
                  maxLines: 2,
                  decoration: const InputDecoration(
                    labelText: 'Açık adres (sokak, no, daire)',
                  ),
                  validator: (value) => _required(value, 5),
                ),
                const SizedBox(height: 16),
                TextFormField(
                  controller: _noteController,
                  decoration: const InputDecoration(
                    labelText: 'Firmaya not (isteğe bağlı)',
                    prefixIcon: Icon(Icons.edit_note),
                  ),
                ),
                const SizedBox(height: 16),
                if (_error != null)
                  Text(_error!, style: const TextStyle(color: Colors.red)),
                const SizedBox(height: 16),
                if (_estimateIsCurrent) ...[
                  EstimateCard(
                    estimate: _estimate!,
                    carpetNames: [
                      for (final carpet in _selectedCarpets) carpet.name,
                    ],
                  ),
                  const SizedBox(height: 16),
                ],
                FilledButton(
                  onPressed: _sending
                      ? null
                      : (_estimateIsCurrent ? _send : _calculate),
                  child: _sending
                      ? const SizedBox(
                          height: 20,
                          width: 20,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : Text(
                          _estimateIsCurrent
                              ? 'Siparişi Onayla (${formatPrice(_estimate!.total)})'
                              : 'Fiyatı Hesapla (${_selectedIds.length} halı)',
                        ),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
