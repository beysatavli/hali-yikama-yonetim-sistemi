import 'package:material_ui/material_ui.dart';

import '../models/place.dart';
import '../models/price.dart';
import '../models/quote.dart' show formatPrice;
import '../models/vendor_compare.dart';
import '../models/vendor_search.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/soft.dart';
import 'vendor_detail_screen.dart';

class VendorCompareScreen extends StatefulWidget {
  final List<VendorResult> vendors;
  final Place district;
  final CarpetType carpetType;

  const VendorCompareScreen({
    super.key,
    required this.vendors,
    required this.district,
    required this.carpetType,
  });

  @override
  State<VendorCompareScreen> createState() => _VendorCompareScreenState();
}

class _VendorCompareScreenState extends State<VendorCompareScreen> {
  final _areaController = TextEditingController(text: '6');
  List<CompareItem>? _items;
  List<String> _unavailable = [];
  bool _loading = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _compare();
  }

  @override
  void dispose() {
    _areaController.dispose();
    super.dispose();
  }

  Future<void> _compare() async {
    FocusManager.instance.primaryFocus?.unfocus();
    final area = double.tryParse(
      _areaController.text.trim().replaceAll(',', '.'),
    );
    if (area == null || area <= 0) {
      setState(() => _error = 'Geçerli bir m² girin.');
      return;
    }
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final result = await api.compareVendors(
        [for (final vendor in widget.vendors) vendor.vendor.id],
        widget.district.id,
        widget.carpetType.id,
        area,
      );
      result.items.sort((a, b) => a.total.compareTo(b.total));
      if (!mounted) return;
      setState(() {
        _items = result.items;
        _unavailable = [
          for (final vendor in widget.vendors)
            if (result.unavailableIds.contains(vendor.vendor.id))
              vendor.vendor.companyName,
        ];
      });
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
    final items = _items ?? [];
    return FormPage(
      title: 'Firmaları karşılaştır',
      subtitle: '${widget.district.name}  •  ${widget.carpetType.name}',
      children: [
        const SizedBox(height: 16),
        LabeledField(
          label: 'Halınızın büyüklüğü (m²)',
          child: TextField(
            controller: _areaController,
            keyboardType: const TextInputType.numberWithOptions(decimal: true),
            onSubmitted: (_) => _compare(),
          ),
        ),
        const SizedBox(height: 12),
        FilledButton(
          onPressed: _loading ? null : _compare,
          child: const Text('Hesapla'),
        ),
        const SmallNote(
          'Tahmini fiyattır; kesin fiyat halı incelendikten sonra belli olur.',
        ),
        const SizedBox(height: 16),
        if (_error != null)
          Text(_error!, style: const TextStyle(color: AppColors.error)),
        if (_loading)
          const PageMessage(child: CircularProgressIndicator())
        else ...[
          for (final (index, item) in items.indexed)
            _buildItem(item, cheapest: index == 0 && items.length > 1),
          if (_unavailable.isNotEmpty)
            SmallNote(
              '${_unavailable.join(', ')} bu ilçede bu halı türüne hizmet vermiyor.',
            ),
        ],
      ],
    );
  }

  Widget _buildItem(CompareItem item, {required bool cheapest}) {
    final vendor = widget.vendors
        .firstWhere((result) => result.vendor.id == item.vendorId)
        .vendor;
    return Card(
      child: InkWell(
        onTap: () => Navigator.of(context).push(
          MaterialPageRoute(builder: (_) => VendorDetailScreen(vendor: vendor)),
        ),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              if (cheapest) ...[
                const Text(
                  'En uygun fiyat',
                  style: TextStyle(
                    fontSize: 12,
                    fontWeight: FontWeight.bold,
                    color: AppColors.deep,
                  ),
                ),
                const SizedBox(height: 4),
              ],
              Row(
                children: [
                  Expanded(child: Text(item.companyName, style: headingStyle)),
                  Text(
                    formatPrice(item.total),
                    style: headingStyle.copyWith(fontSize: 20),
                  ),
                ],
              ),
              const SizedBox(height: 8),
              for (final line in item.detailLines)
                Padding(
                  padding: const EdgeInsets.only(top: 2),
                  child: Text(
                    line,
                    style: const TextStyle(fontSize: 13, color: Colors.black54),
                  ),
                ),
            ],
          ),
        ),
      ),
    );
  }
}
