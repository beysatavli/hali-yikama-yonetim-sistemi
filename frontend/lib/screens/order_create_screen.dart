import 'package:flutter/material.dart';

import '../models/carpet.dart';
import '../models/order.dart';
import '../models/vendor.dart';
import '../services/api_service.dart';
import 'carpet_form_screen.dart';
import 'orders_screen.dart';

class OrderCreateScreen extends StatefulWidget {
  final Vendor vendor;
  const OrderCreateScreen({super.key, required this.vendor});
  @override
  State<OrderCreateScreen> createState() => _OrderCreateScreenState();
}

class _OrderCreateScreenState extends State<OrderCreateScreen> {
  final _form = GlobalKey<FormState>();
  final _name = TextEditingController(text: api.currentUser?.fullName ?? '');
  final _phone = TextEditingController(
    text: api.currentUser?.phoneNumber ?? '',
  );
  final _city = TextEditingController(text: 'İstanbul');
  final _district = TextEditingController(text: 'Kadıköy');
  final _neighborhood = TextEditingController(text: 'Moda');
  final _address = TextEditingController();
  final _selected = <int>{};
  List<Carpet> _carpets = [];
  List<PickupSlot> _slots = [];
  int? _slotId;
  bool _loading = true;
  bool _busy = false;
  String? _error;
  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    for (final controller in [
      _name,
      _phone,
      _city,
      _district,
      _neighborhood,
      _address,
    ]) {
      controller.dispose();
    }
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final carpets = await api.getMyCarpets();
      final slots = await api.getPickupSlots(widget.vendor.id);
      if (mounted) {
        setState(() {
          _carpets = carpets;
          _selected.removeWhere(
            (id) => !carpets.any((carpet) => carpet.id == id),
          );
          _slots = slots;
          if (!slots.any((slot) => slot.id == _slotId)) _slotId = null;
          _loading = false;
          _error = null;
        });
      }
    } catch (error) {
      if (mounted) {
        setState(() {
          _error = error is ApiException
              ? error.message
              : 'Bilgiler yüklenemedi. Bağlantıyı kontrol edip tekrar deneyin.';
          _loading = false;
        });
      }
    }
  }

  Future<void> _submit() async {
    if (_busy ||
        !_form.currentState!.validate() ||
        _selected.isEmpty ||
        _slotId == null) {
      return;
    }
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final order = await api.createOrder(
        vendorId: widget.vendor.id,
        carpetIds: _selected.toList(),
        address: {
          'recipient_name': _name.text.trim(),
          'recipient_phone': _phone.text.trim(),
          'city_name': _city.text.trim(),
          'district_name': _district.text.trim(),
          'neighborhood': _neighborhood.text.trim(),
          'address_line': _address.text.trim(),
        },
      );
      String? bookingMessage;
      try {
        await api.bookPickup(order.id, _slotId!);
      } on ApiException catch (error) {
        bookingMessage =
            'Siparişiniz oluşturuldu. Alım saati kaydedilemedi: ${error.message} Aynı sipariş için aşağıdan yeni saat seçebilirsiniz.';
      }
      if (!mounted) return;
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(
          builder: (_) => OrderDetailScreen(
            orderId: order.id,
            initialMessage: bookingMessage,
          ),
        ),
      );
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Widget field(
    String label,
    TextEditingController controller, {
    int min = 2,
    int lines = 1,
    TextInputType? keyboard,
  }) => Padding(
    padding: const EdgeInsets.only(bottom: 14),
    child: TextFormField(
      controller: controller,
      maxLines: lines,
      keyboardType: keyboard,
      decoration: InputDecoration(labelText: label),
      validator: (value) => (value?.trim().length ?? 0) < min
          ? 'Lütfen geçerli bir $label girin.'
          : null,
    ),
  );
  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(title: const Text('Sipariş ve alım randevusu')),
    body: _loading
        ? const Center(child: CircularProgressIndicator())
        : Form(
            key: _form,
            child: ListView(
              padding: const EdgeInsets.all(24),
              children: [
                Text(
                  widget.vendor.companyName,
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                const SizedBox(height: 20),
                if (_error != null) ...[
                  Text(_error!, style: const TextStyle(color: Colors.red)),
                  TextButton(
                    onPressed: _busy ? null : _load,
                    child: const Text('Bilgileri yenile'),
                  ),
                ],
                Text(
                  'Halılarınızı seçin',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                for (final carpet in _carpets)
                  CheckboxListTile(
                    contentPadding: EdgeInsets.zero,
                    value: _selected.contains(carpet.id),
                    title: Text(carpet.name),
                    subtitle: Text(
                      carpet.sqm == null
                          ? 'Ölçü tesiste doğrulanacak'
                          : '${carpet.sqm!.toStringAsFixed(2)} m²',
                    ),
                    onChanged: _busy
                        ? null
                        : (value) => setState(() {
                            if (value == true) {
                              _selected.add(carpet.id);
                            } else {
                              _selected.remove(carpet.id);
                            }
                          }),
                  ),
                OutlinedButton.icon(
                  onPressed: _busy
                      ? null
                      : () async {
                          await Navigator.of(context).push(
                            MaterialPageRoute(
                              builder: (_) => const CarpetFormScreen(),
                            ),
                          );
                          if (mounted) await _load();
                        },
                  icon: const Icon(Icons.add),
                  label: const Text('Yeni halı ekle'),
                ),
                const SizedBox(height: 24),
                Text(
                  'Alım ve teslimat adresi',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 16),
                field('Ad soyad', _name),
                field('Telefon', _phone, min: 1, keyboard: TextInputType.phone),
                field('İl', _city),
                field('İlçe', _district),
                field('Mahalle', _neighborhood, min: 1),
                field('Açık adres', _address, min: 5, lines: 2),
                Text(
                  'Uygun alım saati',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                if (_slots.isEmpty)
                  const Padding(
                    padding: EdgeInsets.symmetric(vertical: 12),
                    child: Text(
                      'Firma henüz uygun alım saati açmamış. Daha sonra tekrar deneyin.',
                    ),
                  )
                else
                  DropdownButton<int>(
                    isExpanded: true,
                    value: _slotId,
                    hint: const Text('Tarih ve saat seçin'),
                    items: _slots
                        .map(
                          (slot) => DropdownMenuItem(
                            value: slot.id,
                            child: Text(slot.label),
                          ),
                        )
                        .toList(),
                    onChanged: _busy
                        ? null
                        : (value) => setState(() => _slotId = value),
                  ),
                const SizedBox(height: 20),
                const Text(
                  'Kesin fiyat, firma tesisindeki fiziksel kontrolün ardından onayınıza sunulur.',
                ),
                const SizedBox(height: 20),
                FilledButton(
                  onPressed: _busy || _selected.isEmpty || _slotId == null
                      ? null
                      : _submit,
                  child: Text(
                    _busy
                        ? 'Talebiniz kaydediliyor…'
                        : 'Sipariş oluştur ve alım talep et',
                  ),
                ),
              ],
            ),
          ),
  );
}
