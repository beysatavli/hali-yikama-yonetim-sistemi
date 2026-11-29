import 'dart:convert';

import 'package:material_ui/material_ui.dart';

import '../theme.dart';
import '../models/address.dart';
import '../models/appointment.dart';
import '../models/carpet.dart';
import '../models/estimate.dart';
import '../models/extra_service.dart';
import '../models/quote.dart' show formatPrice;
import '../models/reorder.dart';
import '../models/stain.dart';
import '../models/vendor.dart';
import '../services/api_service.dart';
import '../widgets/estimate_card.dart';
import '../widgets/slot_picker.dart';
import 'address_form_screen.dart';
import 'stain_form_screen.dart';

class OrderFormScreen extends StatefulWidget {
  final Vendor vendor;
  final ReorderDraft? reorder;

  const OrderFormScreen({super.key, required this.vendor, this.reorder});

  @override
  State<OrderFormScreen> createState() => _OrderFormScreenState();
}

class _OrderFormScreenState extends State<OrderFormScreen> {
  final _formKey = GlobalKey<FormState>();
  final _noteController = TextEditingController();

  List<Carpet> _carpets = [];
  final Set<int> _selectedIds = {};
  final Map<int, List<StainDraft>> _stainDrafts = {};
  final Map<int, Set<int>> _extrasByCarpet = {};
  List<ExtraService> _extraServices = [];
  Set<int> _pricedTypeIds = {};
  List<Address> _addresses = [];
  int? _pickupId;
  int? _deliveryId;
  bool _sameAddress = true;
  PriceEstimate? _estimate;
  String? _estimatedBody;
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
      final addresses = await api.getAddresses();
      final prices = await api.getVendorPrices(widget.vendor.id);
      if (mounted) {
        setState(() {
          _carpets = carpets;
          _slots = slots;
          _extraServices = extras;
          _addresses = addresses;
          _pickupId = addresses.firstOrNull?.id; // the default comes first
          _pricedTypeIds = {for (final price in prices) price.carpetTypeId};
          _applyReorder();
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = 'Bilgiler yüklenemedi.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _applyReorder() {
    final draft = widget.reorder;
    if (draft == null) return;
    final offered = {for (final extra in _extraServices) extra.id};
    for (final carpet in _carpets) {
      final extras = draft.extrasByCarpet[carpet.id];
      if (extras == null || _carpetProblem(carpet) != null) continue;
      _selectedIds.add(carpet.id);
      _extrasByCarpet[carpet.id] = {
        for (final id in extras)
          if (offered.contains(id)) id,
      };
    }
  }

  Address? _addressById(int? id) {
    for (final address in _addresses) {
      if (address.id == id) return address;
    }
    return null;
  }

  Address? get _pickup => _addressById(_pickupId);

  Address? get _delivery => _sameAddress ? _pickup : _addressById(_deliveryId);

  Future<void> _addAddress(ValueChanged<int> onAdded) async {
    final address = await Navigator.of(context).push<Address>(
      MaterialPageRoute(builder: (_) => const AddressFormScreen()),
    );
    if (address == null || !mounted) return;
    setState(() => _addresses = [..._addresses, address]);
    onAdded(address.id);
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
    final note = _noteController.text.trim();
    return {
      'vendor_id': widget.vendor.id,
      'pickup_district_id': _pickup?.districtId,
      'delivery_district_id': _delivery?.districtId,
      if (note.isNotEmpty) 'customer_note': note,
      'pickup_address': _pickup?.toOrderJson(),
      'delivery_address': _delivery?.toOrderJson(),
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
      _estimate != null && jsonEncode(_buildOrderBody()) == _estimatedBody;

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
    try {
      final estimate = await api.previewOrder(body);
      if (!mounted) return;
      setState(() {
        _estimate = estimate;
        _estimatedBody = jsonEncode(body);
      });
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (e) {
      setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _sending = false);
    }
  }

  Future<void> _send() async {
    if (!_checkForm() || !_estimateIsCurrent) return;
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
        await api.bookAppointment(order.id, _selectedSlotId!, 'pickup');
      } catch (e) {
        message = 'Siparişiniz alındı ama saat kaydedilemedi. Sipariş detayından tekrar seçin.';
      }

      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(message)));
      Navigator.of(context).pop();
    } on ApiException catch (e) {
      setState(() {
        _error = '${e.message} Fiyatı tekrar hesaplayın.';
        _estimate = null;
      });
    } catch (e) {
      setState(() => _error = 'Sunucuya bağlanılamadı.');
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
    if (stain == null) return;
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

  Widget _buildAddressPicker(
    String label,
    int? selectedId,
    ValueChanged<int?> onChanged,
  ) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Text(label, style: const TextStyle(fontWeight: FontWeight.bold)),
        const SizedBox(height: 12),
        DropdownButtonFormField<int>(
          key: ValueKey('$label-$selectedId-${_addresses.length}'),
          initialValue: selectedId,
          isExpanded: true,
          decoration: const InputDecoration(labelText: 'Kayıtlı adres'),
          items: [
            for (final address in _addresses)
              DropdownMenuItem(value: address.id, child: Text(address.title)),
          ],
          onChanged: onChanged,
          validator: (value) => value == null ? 'Bir adres seçin.' : null,
        ),
        if (_addressById(selectedId) != null)
          Padding(
            padding: const EdgeInsets.only(top: 8),
            child: Text(
              _addressById(selectedId)!.fullText,
              style: const TextStyle(color: Colors.black54),
            ),
          ),
        Align(
          alignment: Alignment.centerRight,
          child: TextButton.icon(
            onPressed: () => _addAddress(onChanged),
            icon: const Icon(Icons.add),
            label: const Text('Yeni adres'),
          ),
        ),
      ],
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
                _buildAddressPicker(
                  'Alım adresi',
                  _pickupId,
                  (id) => setState(() => _pickupId = id),
                ),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Aynı adrese teslim edilsin'),
                  value: _sameAddress,
                  onChanged: (value) => setState(() => _sameAddress = value),
                ),
                if (!_sameAddress)
                  _buildAddressPicker(
                    'Teslimat adresi',
                    _deliveryId,
                    (id) => setState(() => _deliveryId = id),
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
