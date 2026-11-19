import 'package:material_ui/material_ui.dart';

import '../models/vendor.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'order_form_screen.dart';

class VendorDetailScreen extends StatefulWidget {
  final Vendor vendor;

  const VendorDetailScreen({super.key, required this.vendor});

  @override
  State<VendorDetailScreen> createState() => _VendorDetailScreenState();
}

class _VendorDetailScreenState extends State<VendorDetailScreen> {
  final _api = api;
  late Future<Map<String, double>> _pricesFuture;

  @override
  void initState() {
    super.initState();
    _pricesFuture = _loadPrices();
  }

  Future<Map<String, double>> _loadPrices() async {
    final types = await _api.getCarpetTypes();
    final prices = await _api.getVendorPrices(widget.vendor.id);

    final typeNames = <int, String>{};
    for (final type in types) {
      typeNames[type.id] = type.name;
    }

    final result = <String, double>{};
    for (final price in prices) {
      final name = typeNames[price.carpetTypeId] ?? 'Diğer';
      result[name] = price.pricePerSqm;
    }
    return result;
  }

  void _openOrderForm() {
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => OrderFormScreen(
          vendor: widget.vendor,
        ), //widget.vendor because its outside build
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final vendor = widget.vendor; //widget.vendor because its outside build

    return Scaffold(
      appBar: AppBar(
        title: const Text('Firma Detayı'),
        bottom: const SheetEdge(),
      ), //company's name moved into the big header card
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
          child: FilledButton.icon(
            icon: const Icon(Icons.shopping_cart_checkout),
            label: const Text('Sipariş Ver'),
            onPressed: _openOrderForm,
          ),
        ),
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          _buildHeader(vendor),
          const SizedBox(height: 16),
          Row(
            children: [
              Expanded(
                child: _infoTile(
                  Icons.shopping_bag_outlined,
                  '${vendor.minimumOrderAmount.toStringAsFixed(0)} TL',
                  'Min. sipariş',
                ),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: _infoTile(
                  Icons.schedule,
                  vendor.estimatedServiceDays == null
                      ? '-'
                      : '${vendor.estimatedServiceDays} gün',
                  'Tahmini teslim',
                ),
              ),
            ],
          ),
          const SizedBox(height: 12),
          Card(
            child: ListTile(
              leading: const Icon(Icons.phone, color: AppColors.green),
              title: Text(vendor.phoneNumber),
              subtitle: const Text('Telefon'),
            ),
          ),
          const SizedBox(height: 24),
          const Text(
            'Fiyat Listesi',
            style: TextStyle(
              fontSize: 20,
              fontWeight: FontWeight.bold,
              color: AppColors.green,
            ),
          ),
          const Text('Fiyatlar metrekare başınadır.'),
          const SizedBox(height: 8),
          FutureBuilder<Map<String, double>>(
            future: _pricesFuture,
            builder: (context, snapshot) {
              if (snapshot.connectionState == ConnectionState.waiting) {
                return const Padding(
                  padding: EdgeInsets.all(24),
                  child: Center(child: CircularProgressIndicator()),
                );
              }
              if (snapshot.hasError) {
                return const Text('Fiyatlar yüklenemedi.');
              }

              final prices = snapshot.data!;
              if (prices.isEmpty) {
                return const Text('Bu firma henüz fiyat eklememiş.');
              }

              return Column(
                children: [
                  for (final entry in prices.entries)
                    _priceCard(entry.key, entry.value),
                ],
              );
            },
          ),
        ],
      ),
    );
  }

  Widget _buildHeader(Vendor vendor) {
    return Container(
      padding: const EdgeInsets.all(20),
      decoration: BoxDecoration(
        color: AppColors.green,
        borderRadius: BorderRadius.circular(24),
      ),
      child: Row(
        children: [
          CircleAvatar(
            radius: 32,
            backgroundColor: AppColors.sand,
            child: Text(
              vendor.companyName[0],
              style: const TextStyle(
                fontSize: 28,
                fontWeight: FontWeight.bold,
                color: Colors.white,
              ),
            ),
          ),
          const SizedBox(width: 16),
          Expanded(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(
                  vendor.companyName,
                  style: const TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.bold,
                    color: Colors.white,
                  ),
                ),
                if (vendor.description != null) ...[
                  const SizedBox(height: 4),
                  Text(
                    vendor.description!,
                    style: const TextStyle(color: Colors.white70),
                  ),
                ],
              ],
            ),
          ),
        ],
      ),
    );
  }

  Widget _infoTile(IconData icon, String value, String label) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            Icon(icon, color: AppColors.green),
            const SizedBox(height: 8),
            Text(
              value,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            Text(label, style: const TextStyle(color: Colors.black54)),
          ],
        ),
      ),
    );
  }

  Widget _priceCard(String name, double price) {
    return Card(
      child: ListTile(
        leading: CircleAvatar(
          backgroundColor: AppColors.green.withValues(alpha: 0.12),
          child: const Icon(Icons.texture, color: AppColors.green),
        ),
        title: Text(name, style: const TextStyle(fontWeight: FontWeight.w600)),
        trailing: Container(
          padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
          decoration: BoxDecoration(
            color: AppColors.green,
            borderRadius: BorderRadius.circular(20),
          ),
          child: Text(
            '${price.toStringAsFixed(0)} TL / m²',
            style: const TextStyle(
              color: Colors.white,
              fontWeight: FontWeight.bold,
            ),
          ),
        ),
      ),
    );
  }
}
