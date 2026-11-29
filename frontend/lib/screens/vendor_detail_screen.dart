import 'package:material_ui/material_ui.dart';

import '../models/extra_service.dart';
import '../models/vendor.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/campaign_list.dart';
import '../widgets/vendor_reviews.dart';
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
  late Future<List<ServiceArea>> _areasFuture;
  late Future<List<ExtraService>> _extrasFuture;

  @override
  void initState() {
    super.initState();
    _pricesFuture = _loadPrices();
    _areasFuture = _api.getServiceAreas(widget.vendor.id);
    _extrasFuture = _api.getExtraServices(widget.vendor.id);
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
          const SizedBox(height: 8),
          _buildIntro(vendor),
          const SizedBox(height: 8),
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
          const SizedBox(height: 8),
          _buildDetails(vendor),
          const SizedBox(height: 8),
          _buildPriceList(),
          const SizedBox(height: 8),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  _buildSectionTitle('Kampanyalar'),
                  const SizedBox(height: 4),
                  CampaignList(vendorId: vendor.id),
                ],
              ),
            ),
          ),
          const SizedBox(height: 8),
          VendorReviews(vendorId: vendor.id),
        ],
      ),
    );
  }

  Widget _buildHeader(Vendor vendor) {
    return Card(
      clipBehavior: Clip.antiAlias,
      child: SizedBox(
        height: 200,
        child: Stack(
          fit: StackFit.expand,
          children: [
            // TODO: later load the company's own photo with Image.network
            Image.asset('assets/images/vendor_header.jpg', fit: BoxFit.cover),
            const DecoratedBox(
              decoration: BoxDecoration(
                gradient: LinearGradient(
                  begin: Alignment.topCenter,
                  end: Alignment.bottomCenter,
                  colors: [Colors.transparent, Colors.black54],
                ),
              ),
            ),
            Positioned(
              left: 20,
              right: 20,
              bottom: 16,
              child: Text(
                vendor.companyName,
                style: const TextStyle(
                  fontSize: 26,
                  fontWeight: FontWeight.bold,
                  color: Colors.white,
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _infoTile(IconData icon, String value, String label) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          children: [
            Icon(icon, color: AppColors.icon),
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

  Widget _buildPriceRow(String name, double price) {
    return ListTile(
      contentPadding: EdgeInsets.zero,
      leading: CircleAvatar(
        backgroundColor: AppColors.iconCircle.withValues(alpha: 0.12),
        child: const Icon(Icons.texture, color: AppColors.icon),
      ),
      title: Text(name, style: const TextStyle(fontWeight: FontWeight.w600)),
      trailing: Container(
        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
        decoration: BoxDecoration(
          color: AppColors.highlight,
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
    );
  }

  Widget _buildIconRow(IconData icon, String text) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 20, color: AppColors.icon),
        const SizedBox(width: 10),
        Expanded(child: Text(text)),
      ],
    );
  }

  Widget _buildSectionTitle(String text) {
    return Text(
      text,
      style: const TextStyle(
        fontSize: 18,
        fontWeight: FontWeight.bold,
        color: AppColors.title,
      ),
    );
  }

  Widget _buildIntro(Vendor vendor) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            if (vendor.description != null) ...[
              Text(vendor.description!, style: const TextStyle(fontSize: 15)),
              const SizedBox(height: 14),
            ],
            _buildServiceAreas(),
            const SizedBox(height: 10),
            _buildIconRow(Icons.phone_outlined, vendor.phoneNumber),
            if (vendor.email != null) ...[
              const SizedBox(height: 10),
              _buildIconRow(Icons.mail_outline, vendor.email!),
            ],
          ],
        ),
      ),
    );
  }

  Widget _buildServiceAreas() {
    return FutureBuilder<List<ServiceArea>>(
      future: _areasFuture,
      builder: (context, snapshot) {
        var text = 'Hizmet bölgesi yükleniyor...';
        if (snapshot.hasError) {
          text = 'Hizmet bölgesi belirtilmemiş.';
        } else if (snapshot.hasData) {
          final byCity = <String, List<String>>{};
          for (final area in snapshot.data!) {
            byCity.putIfAbsent(area.cityName, () => []).add(area.districtName);
          }
          text = byCity.isEmpty
              ? 'Hizmet bölgesi belirtilmemiş.'
              : byCity.entries
                    .map((e) => '${e.key}: ${e.value.join(', ')}')
                    .join('\n');
        }
        return _buildIconRow(Icons.location_on_outlined, text);
      },
    );
  }

  Widget _buildDetails(Vendor vendor) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _buildSectionTitle('Detaylar'),
            const SizedBox(height: 12),
            Text(vendor.description ?? 'Açıklama eklenmemiş.'),
            const SizedBox(height: 16),
            const Text(
              'Açık adres',
              style: TextStyle(fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 4),
            // TODO: show the real address once the backend returns one for vendors
            const Text(
              'Adres bilgisi henüz eklenmemiş.',
              style: TextStyle(color: Colors.black54),
            ),
            const SizedBox(height: 16),
            const Text(
              'Sunulan ek hizmetler',
              style: TextStyle(fontWeight: FontWeight.w600),
            ),
            const SizedBox(height: 8),
            FutureBuilder<List<ExtraService>>(
              future: _extrasFuture,
              builder: (context, snapshot) {
                if (snapshot.connectionState == ConnectionState.waiting) {
                  return const Text('Yükleniyor...');
                }
                if (snapshot.hasError || snapshot.data!.isEmpty) {
                  return const Text(
                    'Bu firma ek hizmet sunmuyor.',
                    style: TextStyle(color: Colors.black54),
                  );
                }
                return Column(
                  children: [
                    for (final service in snapshot.data!)
                      Padding(
                        padding: const EdgeInsets.symmetric(vertical: 4),
                        child: Row(
                          children: [
                            const Icon(
                              Icons.check_circle_outline,
                              size: 18,
                              color: AppColors.icon,
                            ),
                            const SizedBox(width: 8),
                            Expanded(child: Text(service.name)),
                            Text(
                              service.priceText,
                              style: const TextStyle(color: Colors.black54),
                            ),
                          ],
                        ),
                      ),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildPriceList() {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            _buildSectionTitle('Fiyat Listesi'),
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
                      _buildPriceRow(entry.key, entry.value),
                  ],
                );
              },
            ),
          ],
        ),
      ),
    );
  }
}
