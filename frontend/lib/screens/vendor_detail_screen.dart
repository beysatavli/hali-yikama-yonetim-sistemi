import 'package:material_ui/material_ui.dart';

import '../models/extra_service.dart';
import '../models/feedback.dart';
import '../models/vendor.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/featured_badge.dart';
import '../widgets/campaign_list.dart';
import '../widgets/vendor_reviews.dart';
import 'order_form_screen.dart';
import '../widgets/soft.dart';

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
  late Future<List<Review>> _reviewsFuture;
  bool _aboutOpen = false; // 'Daha fazla göster' is pressed

  @override
  void initState() {
    super.initState();
    _pricesFuture = _loadPrices();
    _areasFuture = _api.getServiceAreas(widget.vendor.id);
    _extrasFuture = _api.getExtraServices(widget.vendor.id);
    _reviewsFuture = _api.getReviews(widget.vendor.id);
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
      body: FlatFields(
        child: ListView(
          padding: EdgeInsets.zero,
          children: [
            _buildCover(),
            // the page color panel slides up over the bottom of the photo
            Transform.translate(
              offset: const Offset(0, -28),
              child: Container(
                padding: const EdgeInsets.fromLTRB(20, 24, 20, 0),
                decoration: BoxDecoration(
                  color: Theme.of(context).scaffoldBackgroundColor,
                  borderRadius: const BorderRadius.vertical(
                    top: Radius.circular(28),
                  ),
                ),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.stretch,
                  children: [
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            vendor.companyName,
                            style: serifStyle.copyWith(fontSize: 28),
                          ),
                        ),
                        if (vendor.isFeatured) const FeaturedBadge(),
                      ],
                    ),
                    const SizedBox(height: 6),
                    _buildRating(),
                    const SizedBox(height: 20),
                    _buildStats(vendor),
                    const SizedBox(height: 28),
                    _buildSectionTitle('Hakkında'),
                    const SizedBox(height: 8),
                    _buildAbout(vendor),
                    const SizedBox(height: 24),
                    _buildSectionTitle('Hizmetleri'),
                    const SizedBox(height: 10),
                    _buildServices(),
                    const SizedBox(height: 24),
                    _buildSectionTitle('İletişim'),
                    const SizedBox(height: 10),
                    _buildIconRow(Icons.phone_outlined, vendor.phoneNumber),
                    if (vendor.email != null) ...[
                      const SizedBox(height: 10),
                      _buildIconRow(Icons.mail_outline, vendor.email!),
                    ],
                    const SizedBox(height: 16),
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
                    const SizedBox(height: 24),
                  ],
                ),
              ),
            ),
          ],
        ),
      ),
    );
  }

  // the photo with the round back button on it
  Widget _buildCover() {
    return SizedBox(
      height: 260,
      child: Stack(
        fit: StackFit.expand,
        children: [
          // TODO: later load the company's own photo with Image.network
          Image.asset('assets/images/vendor_header.jpg', fit: BoxFit.cover),
          SafeArea(
            child: Align(
              alignment: Alignment.topLeft,
              child: Padding(
                padding: const EdgeInsets.fromLTRB(20, 8, 0, 0),
                child: SoftIconButton(
                  icon: Icons.arrow_back,
                  tooltip: 'Geri',
                  onPressed: () => Navigator.of(context).pop(),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _buildRating() {
    return FutureBuilder<List<Review>>(
      future: _reviewsFuture,
      builder: (context, snapshot) {
        final reviews = snapshot.data ?? [];
        final average = averageRating(reviews);
        return Row(
          children: [
            Icon(
              average == null ? Icons.star_outline : Icons.star,
              size: 20,
              color: AppColors.star,
            ),
            const SizedBox(width: 4),
            Text(
              average == null
                  ? 'Henüz değerlendirme yok'
                  : '${average.toStringAsFixed(1)} (${reviews.length} yorum)',
              style: const TextStyle(color: Colors.black54),
            ),
          ],
        );
      },
    );
  }

  // white box with three facts side by side
  Widget _buildStats(Vendor vendor) {
    const value = TextStyle(fontSize: 15, fontWeight: FontWeight.w600);
    final divider = VerticalDivider(width: 1, color: AppColors.pageBackground);

    return Container(
      padding: const EdgeInsets.symmetric(vertical: 14),
      decoration: BoxDecoration(
        color: Colors.white,
        borderRadius: BorderRadius.circular(20),
      ),
      child: IntrinsicHeight(
        child: Row(
          children: [
            Expanded(
              child: _buildStat(
                Icons.shopping_bag_outlined,
                Text(
                  '${vendor.minimumOrderAmount.toStringAsFixed(0)} TL',
                  style: value,
                ),
                'Min. sipariş',
              ),
            ),
            divider,
            Expanded(
              child: _buildStat(
                Icons.schedule,
                Text(
                  vendor.estimatedServiceDays == null
                      ? '-'
                      : '${vendor.estimatedServiceDays} gün',
                  style: value,
                ),
                'Tahmini teslim',
              ),
            ),
            divider,
            Expanded(
              child: _buildStat(
                Icons.location_on_outlined,
                _buildLocation(value),
                'Konum',
              ),
            ),
          ],
        ),
      ),
    );
  }

  Widget _buildStat(IconData icon, Widget value, String label) {
    return Padding(
      padding: const EdgeInsets.symmetric(horizontal: 8),
      child: Column(
        children: [
          Icon(icon, color: AppColors.deep),
          const SizedBox(height: 6),
          value,
          const SizedBox(height: 2),
          Text(
            label,
            style: const TextStyle(fontSize: 12, color: Colors.black54),
          ),
        ],
      ),
    );
  }

  Widget _buildLocation(TextStyle style) {
    return FutureBuilder<List<ServiceArea>>(
      future: _areasFuture,
      builder: (context, snapshot) {
        var text = '...';
        if (snapshot.hasError || (snapshot.hasData && snapshot.data!.isEmpty)) {
          text = '-';
        } else if (snapshot.hasData) {
          // TODO: the backend doesn't store where a firm is based yet,
          // so this shows the first service area as a stand-in
          final area = snapshot.data!.first;
          text = '${area.districtName} / ${area.cityName}';
        }
        return Text(
          text,
          style: style.copyWith(fontSize: 13),
          textAlign: TextAlign.center,
          maxLines: 2,
          overflow: TextOverflow.ellipsis,
        );
      },
    );
  }

  Widget _buildAbout(Vendor vendor) {
    final text = vendor.description ?? 'Açıklama eklenmemiş.';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(
          text,
          maxLines: _aboutOpen ? null : 3,
          overflow: _aboutOpen ? TextOverflow.visible : TextOverflow.ellipsis,
        ),
        if (text.length > 110)
          TextButton.icon(
            onPressed: () => setState(() => _aboutOpen = !_aboutOpen),
            iconAlignment: IconAlignment.end,
            icon: Icon(_aboutOpen ? Icons.expand_less : Icons.expand_more),
            label: Text(_aboutOpen ? 'Daha az göster' : 'Daha fazla göster'),
            style: TextButton.styleFrom(
              padding: EdgeInsets.zero,
              alignment: Alignment.centerLeft,
              minimumSize: const Size(0, 40),
            ),
          ),
      ],
    );
  }

  // the extra services as small pills
  Widget _buildServices() {
    return FutureBuilder<List<ExtraService>>(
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
        return Wrap(
          spacing: 8,
          runSpacing: 8,
          children: [
            for (final service in snapshot.data!)
              Container(
                padding: const EdgeInsets.symmetric(
                  horizontal: 14,
                  vertical: 8,
                ),
                decoration: BoxDecoration(
                  color: Colors.white,
                  borderRadius: BorderRadius.circular(14),
                ),
                child: Text(
                  service.name,
                  style: const TextStyle(
                    fontSize: 13,
                    fontWeight: FontWeight.w500,
                    color: AppColors.deep,
                  ),
                ),
              ),
          ],
        );
      },
    );
  }

  Widget _buildPriceRow(String name, double price) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        children: [
          Expanded(child: Text(name)),
          Text(
            '${price.toStringAsFixed(0)} TL / m²',
            style: serifStyle.copyWith(fontSize: 17),
          ),
        ],
      ),
    );
  }

  Widget _buildIconRow(IconData icon, String text) {
    return Row(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Icon(icon, size: 20, color: AppColors.deep),
        const SizedBox(width: 10),
        Expanded(child: Text(text)),
      ],
    );
  }

  Widget _buildSectionTitle(String text) {
    return Text(text, style: headingStyle);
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
