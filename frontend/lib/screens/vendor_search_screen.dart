import 'package:material_ui/material_ui.dart';

import '../models/place.dart';
import '../models/price.dart';
import '../models/vendor_search.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'vendor_compare_screen.dart';
import 'vendor_detail_screen.dart';
import '../widgets/featured_badge.dart';
import '../widgets/soft.dart';

class VendorSearchScreen extends StatefulWidget {
  const VendorSearchScreen({super.key});

  @override
  State<VendorSearchScreen> createState() => _VendorSearchScreenState();
}

class _VendorSearchScreenState extends State<VendorSearchScreen> {
  final _filters = VendorFilters();
  final _priceController = TextEditingController();
  final _panelController = ExpansibleController();

  List<Place> _cities = [];
  List<Place> _districts = [];
  List<CarpetType> _types = [];
  List<VendorResult>? _results;
  final Set<int> _compareIds = {};
  bool _loading = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadOptions();
    _search();
  }

  @override
  void dispose() {
    _priceController.dispose();
    _panelController.dispose();
    super.dispose();
  }

  Future<void> _loadOptions() async {
    try {
      final cities = await api.getCities();
      final types = await api.getCarpetTypes();
      if (mounted) {
        setState(() {
          _cities = cities;
          _types = types;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = 'Filtreler yüklenemedi.');
    }
  }

  Future<void> _selectCity(Place? city) async {
    setState(() {
      _filters.city = city;
      _filters.district = null;
      _districts = [];
    });
    if (city == null) return;
    try {
      final districts = await api.getDistricts(city.id);
      if (mounted) setState(() => _districts = districts);
    } catch (e) {
      if (mounted) setState(() => _error = 'İlçeler yüklenemedi.');
    }
  }

  Future<void> _search() async {
    FocusManager.instance.primaryFocus?.unfocus();
    if (_panelController.isExpanded) _panelController.collapse();
    _filters.maxPrice = double.tryParse(
      _priceController.text.trim().replaceAll(',', '.'),
    );
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final district = _filters.district;
      final results = _filters.sort == 'recommended' && district != null
          ? await api.recommendVendors(district.id, _filters.carpetType?.id)
          : await api.searchVendors(_filters.toQuery());
      if (mounted) {
        setState(() {
          _results = results;
          // keep ticks only for firms that are still in the list
          _compareIds.retainWhere(
            (id) => results.any((result) => result.vendor.id == id),
          );
        });
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  void _toggleCompare(int vendorId) {
    setState(() {
      if (!_compareIds.remove(vendorId) && _compareIds.length < 6) {
        _compareIds.add(vendorId);
      }
    });
  }

  void _openCompare(List<VendorResult> results) {
    final district = _filters.district;
    final carpetType = _filters.carpetType;
    if (district == null || carpetType == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(
          content: Text(
            'Karşılaştırmak için Filtreler\'den ilçe ve halı türü seçin.',
          ),
        ),
      );
      return;
    }
    Navigator.of(context).push(
      MaterialPageRoute(
        builder: (_) => VendorCompareScreen(
          vendors: [
            for (final result in results)
              if (_compareIds.contains(result.vendor.id)) result,
          ],
          district: district,
          carpetType: carpetType,
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final results = _results ?? [];

    return FormPage(
      title: 'Firma ara',
      bottomButton: _compareIds.length < 2
          ? null
          : FilledButton.icon(
              onPressed: () => _openCompare(results),
              icon: const Icon(Icons.compare_arrows),
              label: Text('Karşılaştır (${_compareIds.length})'),
            ),
      children: [
        const SizedBox(height: 16),
        TextField(
          decoration: const InputDecoration(
            hintText: 'Firma adı',
            prefixIcon: Icon(Icons.search),
          ),
          textInputAction: TextInputAction.search,
          onChanged: (value) => _filters.text = value,
          onSubmitted: (_) => _search(),
        ),
        const SizedBox(height: 8),
        // fields inside the white filter box get the page color
        Builder(
          builder: (context) {
            final theme = Theme.of(context);
            return Theme(
              data: theme.copyWith(
                inputDecorationTheme: theme.inputDecorationTheme.copyWith(
                  fillColor: AppColors.pageBackground,
                ),
              ),
              child: _buildFilters(),
            );
          },
        ),
        const SizedBox(height: 8),
        FilledButton(
          onPressed: _loading ? null : _search,
          child: const Text('Ara'),
        ),
        if (_filters.sort == 'recommended' && _filters.district == null)
          const SmallNote(
            'Size özel öneriler için Filtreler\'den ilçenizi seçin.',
          ),
        const SizedBox(height: 16),
        if (_error != null)
          Text(_error!, style: const TextStyle(color: AppColors.error)),
        if (_loading)
          const PageMessage(child: CircularProgressIndicator())
        else if (_results != null && results.isEmpty)
          const PageMessage(child: Text('Bu filtrelere uygun firma yok.'))
        else ...[
          if (results.length > 1)
            const SmallNote(
              'Fiyatları karşılaştırmak için en az 2 firmayı işaretleyin.',
            ),
          const SizedBox(height: 8),
          for (final result in results) _buildResult(result),
        ],
      ],
    );
  }

  Widget _buildFilters() {
    return Card(
      clipBehavior: Clip.antiAlias,
      child: ExpansionTile(
        controller: _panelController,
        leading: const Icon(Icons.tune, color: AppColors.deep),
        title: const Text('Filtreler'),
        shape: const Border(),
        childrenPadding: const EdgeInsets.fromLTRB(16, 8, 16, 16),
        children: [
          _buildDropdown('İl', _filters.city, {
            for (final city in _cities) city: city.name,
          }, _selectCity),
          _buildDropdown(
            'İlçe',
            _filters.district,
            {for (final district in _districts) district: district.name},
            (value) => setState(() => _filters.district = value),
            key: ValueKey('district-${_filters.city?.id}'),
          ),
          _buildDropdown('Halı türü', _filters.carpetType, {
            for (final type in _types) type: type.name,
          }, (value) => setState(() => _filters.carpetType = value)),
          if (_filters.carpetType != null)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: TextField(
                controller: _priceController,
                keyboardType: const TextInputType.numberWithOptions(
                  decimal: true,
                ),
                decoration: const InputDecoration(
                  labelText: 'En fazla m² fiyatı (TL)',
                ),
              ),
            ),
          _buildDropdown('En geç teslim', _filters.maxDays, {
            for (final days in [1, 2, 3, 5, 7]) days: '$days gün',
          }, (value) => setState(() => _filters.maxDays = value)),
          _buildDropdown('En az puan', _filters.minRating, {
            for (final rating in [3, 4, 5]) rating: '$rating ve üzeri',
          }, (value) => setState(() => _filters.minRating = value)),
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            title: const Text('Yalnızca uygun alım saati olanlar'),
            value: _filters.onlyAvailable,
            onChanged: (value) =>
                setState(() => _filters.onlyAvailable = value),
          ),
          DropdownButtonFormField<String>(
            initialValue: _filters.sort,
            isExpanded: true,
            decoration: const InputDecoration(labelText: 'Sırala'),
            items: [
              for (final entry in vendorSortNames.entries)
                DropdownMenuItem(value: entry.key, child: Text(entry.value)),
            ],
            onChanged: (value) => setState(() => _filters.sort = value!),
          ),
        ],
      ),
    );
  }

  Widget _buildDropdown<T>(
    String label,
    T? selected,
    Map<T, String> options,
    ValueChanged<T?> onChanged, {
    Key? key,
  }) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 12),
      child: DropdownButtonFormField<T?>(
        key: key,
        initialValue: selected,
        isExpanded: true,
        decoration: InputDecoration(labelText: label),
        items: [
          DropdownMenuItem<T?>(value: null, child: const Text('Hepsi')),
          for (final entry in options.entries)
            DropdownMenuItem<T?>(value: entry.key, child: Text(entry.value)),
        ],
        onChanged: onChanged,
      ),
    );
  }

  Widget _buildResult(VendorResult result) {
    return Card(
      child: ListTile(
        leading: Checkbox(
          value: _compareIds.contains(result.vendor.id),
          activeColor: AppColors.deep,
          onChanged: (_) => _toggleCompare(result.vendor.id),
        ),
        title: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text(result.vendor.companyName, style: headingStyle),
            if (result.vendor.isFeatured) ...[
              const SizedBox(height: 4),
              const FeaturedBadge(),
            ],
          ],
        ),
        subtitle: Text(
          [result.detailText, result.ratingText, result.pickupText].join('\n'),
        ),
        isThreeLine: true,
        trailing: const Icon(Icons.chevron_right),
        onTap: () => Navigator.of(context).push(
          MaterialPageRoute(
            builder: (_) => VendorDetailScreen(vendor: result.vendor),
          ),
        ),
      ),
    );
  }
}
