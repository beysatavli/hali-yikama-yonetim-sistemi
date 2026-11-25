import 'dart:async';

import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../models/delivery_qr.dart';
import '../models/order.dart';
import '../services/api_service.dart';
import '../theme.dart';

class DeliveryQrScreen extends StatefulWidget {
  final OrderItem item;

  const DeliveryQrScreen({super.key, required this.item});

  @override
  State<DeliveryQrScreen> createState() => _DeliveryQrScreenState();
}

class _DeliveryQrScreenState extends State<DeliveryQrScreen> {
  DeliveryQr? _qr;
  Timer? _timer;
  bool _loading = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
    _timer = Timer.periodic(const Duration(seconds: 1), (_) => setState(() {}));
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final qr = await api.getDeliveryQr(widget.item.id);
      if (mounted) setState(() => _qr = qr);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(widget.item.name), bottom: const SheetEdge()),
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: _buildContent(),
        ),
      ),
    );
  }

  Widget _buildContent() {
    if (_loading) return const CircularProgressIndicator();
    if (_error != null) {
      return Text(_error!, textAlign: TextAlign.center);
    }

    final seconds = _qr!.secondsLeft(DateTime.now());
    if (seconds == 0) {
      return Column(
        children: [
          const Text('Kodun süresi doldu.'),
          const SizedBox(height: 16),
          FilledButton(onPressed: _load, child: const Text('Yeni kod al')),
        ],
      );
    }

    final minutes = seconds ~/ 60;
    final rest = (seconds % 60).toString().padLeft(2, '0');
    return Column(
      children: [
        Container(
          color: Colors.white,
          padding: const EdgeInsets.all(12),
          child: QrImageView(data: _qr!.payload, size: 280),
        ),
        const SizedBox(height: 16),
        Text('Kalan süre: $minutes:$rest'),
        TextButton(
          onPressed: () async {
            final qr = _qr!;
            if (qr.secondsLeft(DateTime.now()) == 0) return;
            var message = 'Teslim kodu kopyalandı.';
            try {
              await Clipboard.setData(ClipboardData(text: qr.payload));
            } on PlatformException {
              message = 'Kod kopyalanamadı. QR kodunu kuryeye gösterin.';
            }
            if (!mounted) return;
            ScaffoldMessenger.of(context).showSnackBar(
              SnackBar(content: Text(message)),
            );
          },
          child: const Text('Teslim kodunu kopyala'),
        ),
        const SizedBox(height: 8),
        const Text(
          'Bu kodu yalnızca halınızı teslim alırken kuryeye gösterin.',
          textAlign: TextAlign.center,
          style: TextStyle(color: Colors.black54),
        ),
      ],
    );
  }
}
