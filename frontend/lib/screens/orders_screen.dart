import 'dart:async';

import 'package:flutter/material.dart';

import '../models/order.dart';
import '../services/api_service.dart';

class OrdersScreen extends StatefulWidget {
  const OrdersScreen({super.key});
  @override
  State<OrdersScreen> createState() => _OrdersScreenState();
}

class _OrdersScreenState extends State<OrdersScreen> {
  late Future<List<CustomerOrder>> _orders;
  @override
  void initState() {
    super.initState();
    _orders = api.getMyOrders();
  }

  Future<void> _refresh() async {
    setState(() => _orders = api.getMyOrders());
    await _orders;
  }

  @override
  Widget build(BuildContext context) => FutureBuilder<List<CustomerOrder>>(
    future: _orders,
    builder: (context, snapshot) {
      if (snapshot.connectionState == ConnectionState.waiting) {
        return const Center(child: CircularProgressIndicator());
      }
      if (snapshot.hasError) {
        return Center(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              const Text('Siparişler yüklenemedi.'),
              TextButton(onPressed: _refresh, child: const Text('Tekrar dene')),
            ],
          ),
        );
      }
      final orders = snapshot.data ?? [];
      return RefreshIndicator(
        onRefresh: _refresh,
        child: ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Row(
              children: [
                const Expanded(
                  child: Text('Siparişlerinizi buradan takip edebilirsiniz.'),
                ),
                IconButton(
                  onPressed: _refresh,
                  tooltip: 'Yenile',
                  icon: const Icon(Icons.refresh),
                ),
              ],
            ),
            if (orders.isEmpty)
              const Padding(
                padding: EdgeInsets.all(25),
                child: Text(
                  'Henüz siparişiniz yok. Firmalar sekmesinden bir firma seçerek başlayın.',
                ),
              ),
            for (final order in orders)
              Card(
                child: ListTile(
                  title: Text('Sipariş #${order.id}'),
                  subtitle: Text(
                    '${order.carpets.join(', ')}\n${orderStatusLabel(order.status)}',
                  ),
                  isThreeLine: true,
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () async {
                    await Navigator.of(context).push(
                      MaterialPageRoute(
                        builder: (_) => OrderDetailScreen(orderId: order.id),
                      ),
                    );
                    if (mounted) unawaited(_refresh());
                  },
                ),
              ),
          ],
        ),
      );
    },
  );
}

class OrderDetailScreen extends StatefulWidget {
  final int orderId;
  final String? initialMessage;
  const OrderDetailScreen({
    super.key,
    required this.orderId,
    this.initialMessage,
  });
  @override
  State<OrderDetailScreen> createState() => _OrderDetailScreenState();
}

class _OrderDetailScreenState extends State<OrderDetailScreen> {
  CustomerOrder? _order;
  List<CustomerAppointment> _appointments = [];
  List<PickupSlot> _slots = [];
  int? _slotId;
  bool _loading = true;
  bool _busy = false;
  String? _error;
  Timer? _timer;
  CustomerAppointment? get _open {
    for (final appointment in _appointments) {
      if (appointment.isOpen) return appointment;
    }
    return null;
  }

  @override
  void initState() {
    super.initState();
    _error = widget.initialMessage;
    unawaited(_load());
    _timer = Timer.periodic(const Duration(seconds: 8), (_) {
      if (!_busy) unawaited(_load());
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final order = await api.getOrder(widget.orderId);
      final appointments = await api.getAppointments(widget.orderId);
      final bookable =
          ['pending', 'pickup_scheduled'].contains(order.status) &&
          !appointments.any((item) => item.isOpen);
      final slots = bookable
          ? await api.getPickupSlots(order.vendorId)
          : <PickupSlot>[];
      if (mounted) {
        setState(() {
          _order = order;
          _appointments = appointments;
          _slots = slots;
          if (!slots.any((item) => item.id == _slotId)) _slotId = null;
          _loading = false;
        });
      }
    } on ApiException catch (error) {
      if (mounted) {
        setState(() {
          _error = error.message;
          _loading = false;
        });
      }
    }
  }

  Future<void> _act(Future<void> Function() action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      await _load();
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final order = _order;
    final appointment = _open;
    return Scaffold(
      appBar: AppBar(
        title: Text('Sipariş #${widget.orderId}'),
        actions: [
          IconButton(
            tooltip: 'Yenile',
            onPressed: _busy
                ? null
                : () {
                    setState(() => _error = null);
                    unawaited(_load());
                  },
            icon: const Icon(Icons.refresh),
          ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : ListView(
              padding: const EdgeInsets.all(24),
              children: [
                if (_error != null)
                  Padding(
                    padding: const EdgeInsets.only(bottom: 20),
                    child: Text(
                      _error!,
                      style: const TextStyle(color: Colors.red),
                    ),
                  ),
                if (order != null) ...[
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(22),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            orderStatusLabel(order.status),
                            style: Theme.of(context).textTheme.titleLarge,
                          ),
                          const SizedBox(height: 12),
                          Text(order.carpets.join(', ')),
                          const SizedBox(height: 12),
                          const Text(
                            'Kesin fiyat, tesisteki fiziksel kontrolün ardından onayınıza sunulur.',
                          ),
                        ],
                      ),
                    ),
                  ),
                  const SizedBox(height: 20),
                  if (appointment != null) ...[
                    Text(
                      orderStatusLabel(appointment.status),
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 12),
                    if (appointment.source == 'vendor' &&
                        appointment.status == 'requested') ...[
                      FilledButton(
                        onPressed: _busy
                            ? null
                            : () => _act(
                                () => api.decideAppointment(
                                  appointment.id,
                                  'confirmed',
                                ),
                              ),
                        child: const Text('Firmanın önerisini onayla'),
                      ),
                      TextButton(
                        onPressed: _busy
                            ? null
                            : () => _act(
                                () => api.decideAppointment(
                                  appointment.id,
                                  'rejected',
                                ),
                              ),
                        child: const Text('Öneriyi reddet'),
                      ),
                    ],
                    if (['pending', 'pickup_scheduled'].contains(order.status))
                      TextButton(
                        onPressed: _busy
                            ? null
                            : () => _act(
                                () => api.decideAppointment(
                                  appointment.id,
                                  'cancelled',
                                ),
                              ),
                        child: const Text('Randevuyu iptal et'),
                      ),
                  ] else if ([
                    'pending',
                    'pickup_scheduled',
                  ].contains(order.status)) ...[
                    Text(
                      'Alım saati seçin',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 12),
                    if (_slots.isEmpty)
                      const Text(
                        'Şu anda uygun saat aralığı yok. Firmanın yeni saat açmasını bekleyip yenileyin.',
                      )
                    else ...[
                      DropdownButton<int>(
                        isExpanded: true,
                        value: _slotId,
                        hint: const Text('Uygun alım saati'),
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
                            : (id) => setState(() => _slotId = id),
                      ),
                      const SizedBox(height: 12),
                      FilledButton(
                        onPressed: _busy || _slotId == null
                            ? null
                            : () => _act(
                                () => api.bookPickup(order.id, _slotId!),
                              ),
                        child: const Text('Alım talep et'),
                      ),
                    ],
                  ],
                  if (_appointments.any((item) => !item.isOpen)) ...[
                    const SizedBox(height: 20),
                    const Text('Önceki randevular'),
                    for (final item in _appointments.where(
                      (item) => !item.isOpen,
                    ))
                      Text('#${item.id} · ${orderStatusLabel(item.status)}'),
                  ],
                ],
              ],
            ),
    );
  }
}
