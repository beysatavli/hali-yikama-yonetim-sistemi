import 'package:material_ui/material_ui.dart';

import '../theme.dart';
import '../models/appointment.dart';
import '../models/carpet.dart';
import '../models/stain.dart';
import '../models/vendor.dart';
import '../services/api_service.dart';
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
  final _cityController = TextEditingController();
  final _districtController = TextEditingController();
  final _neighborhoodController = TextEditingController();
  final _addressController = TextEditingController();
  final _noteController = TextEditingController();

  List<Carpet> _carpets = [];
  final Set<int> _selectedIds = {};
  final Map<int, List<StainDraft>> _stainDrafts = {};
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
      if (mounted) {
        setState(() {
          _carpets = carpets;
          _slots = slots;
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

  Future<void> _send() async {
    if (!_formKey.currentState!.validate()) return;
    if (_selectedIds.isEmpty) {
      setState(() => _error = 'En az bir halı seçin.');
      return;
    }
    if (_selectedSlotId == null) {
      setState(() => _error = 'Bir alım saati seçin.');
      return;
    }

    setState(() {
      _sending = true;
      _error = null;
    });

    final user = api.currentUser!;
    final note = _noteController.text.trim();

    try {
      final order = await api.createOrder(
        vendorId: widget.vendor.id,
        carpetIds: _selectedIds.toList(),
        address: {
          'recipient_name': user.fullName,
          'recipient_phone': user.phoneNumber,
          'city_name': _cityController.text.trim(),
          'district_name': _districtController.text.trim(),
          'neighborhood': _neighborhoodController.text.trim(),
          'address_line': _addressController.text.trim(),
        },
        note: note.isEmpty ? null : note,
      );
      var message = 'Siparişiniz alındı! Saat talebiniz firmaya iletildi.';
      try {
        await api.bookAppointment(order.id, _selectedSlotId!, 'pickup');
      } catch (e) {
        message = 'Siparişiniz alındı ama saat kaydedilemedi. Sipariş detayından tekrar seçin.';
      }

      var stainsFailed = false;
      for (final item in order.items) {
        for (final stain in _stainDrafts[item.carpetId] ?? <StainDraft>[]) {
          try {
            await api.addStain(item.id, stain);
          } catch (e) {
            stainsFailed = true;
          }
        }
      }
      if (stainsFailed) {
        message = '$message Bazı leke bilgileri kaydedilemedi.';
      }

      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(message)));
      Navigator.of(context).pop();
    } on ApiException catch (e) {
      setState(() => _error = e.message);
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
    _cityController.dispose();
    _districtController.dispose();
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
                        carpet.sqm == null
                            ? 'Ölçü girilmedi'
                            : '${carpet.sqm!.toStringAsFixed(2)} m²',
                      ),
                      value: _selectedIds.contains(carpet.id),
                      onChanged: (checked) {
                        setState(() {
                          if (checked == true) {
                            _selectedIds.add(carpet.id);
                          } else {
                            _selectedIds.remove(carpet.id);
                          }
                        });
                      },
                    ),
                    if (_selectedIds.contains(carpet.id))
                      _buildStainDrafts(carpet),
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
                Row(
                  children: [
                    Expanded(
                      child: TextFormField(
                        controller: _cityController,
                        decoration: const InputDecoration(labelText: 'İl'),
                        validator: (value) => _required(value, 2),
                      ),
                    ),
                    const SizedBox(width: 12),
                    Expanded(
                      child: TextFormField(
                        controller: _districtController,
                        decoration: const InputDecoration(labelText: 'İlçe'),
                        validator: (value) => _required(value, 2),
                      ),
                    ),
                  ],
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
                FilledButton(
                  onPressed: _sending ? null : _send,
                  child: _sending
                      ? const SizedBox(
                          height: 20,
                          width: 20,
                          child: CircularProgressIndicator(strokeWidth: 2),
                        )
                      : Text('Siparişi Gönder (${_selectedIds.length} halı)'),
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
