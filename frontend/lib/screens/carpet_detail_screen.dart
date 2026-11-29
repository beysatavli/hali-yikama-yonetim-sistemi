import 'package:material_ui/material_ui.dart';

import '../models/carpet.dart';
import '../models/passport.dart';
import '../models/quote.dart' show formatNumber, formatPrice;
import '../services/api_service.dart';
import '../theme.dart';
import 'carpet_form_screen.dart';
import 'order_detail_screen.dart';

class CarpetDetailScreen extends StatefulWidget {
  final Carpet carpet;

  const CarpetDetailScreen({super.key, required this.carpet});

  @override
  State<CarpetDetailScreen> createState() => _CarpetDetailScreenState();
}

class _CarpetDetailScreenState extends State<CarpetDetailScreen> {
  late Carpet _carpet;
  Map<int, String> _typeNames = {};
  List<PassportEntry>? _history;
  String? _historyError;

  @override
  void initState() {
    super.initState();
    _carpet = widget.carpet;
    _loadTypes();
    _loadHistory();
  }

  Future<void> _loadTypes() async {
    try {
      final types = await api.getCarpetTypes();
      if (mounted) {
        setState(() {
          _typeNames = {for (final type in types) type.id: type.name};
        });
      }
    } catch (e) {
      // the type name is only extra information, the screen works without it
    }
  }

  Future<void> _loadHistory() async {
    try {
      final history = await api.getCarpetPassport(_carpet.id);
      if (mounted) setState(() => _history = history);
    } catch (e) {
      if (mounted) {
        setState(() => _historyError = 'Yıkama geçmişi yüklenemedi.');
      }
    }
  }

  Future<void> _toggleArchive() async {
    final archive = _carpet.isActive;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(archive ? 'Halıyı arşivle' : 'Arşivden çıkar'),
        content: Text(
          archive
              ? '${_carpet.name} listenizden ve sipariş formundan kalkar. Geçmişi silinmez, istediğiniz zaman geri alabilirsiniz.'
              : '${_carpet.name} tekrar listenizde ve sipariş formunda görünür.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(archive ? 'Arşivle' : 'Geri al'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;

    try {
      final updated = await api.setCarpetArchived(_carpet.id, archive);
      if (!mounted) return;
      setState(() => _carpet = updated);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            archive ? 'Halı arşivlendi.' : 'Halı arşivden çıkarıldı.',
          ),
        ),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(e.message)));
    }
  }

  Future<void> _edit() async {
    final updated = await Navigator.of(context).push<Carpet>(
      MaterialPageRoute(builder: (_) => CarpetFormScreen(carpet: _carpet)),
    );
    if (updated == null) return;
    setState(() => _carpet = updated);
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Halı bilgileri güncellendi.')),
    );
  }

  @override
  Widget build(BuildContext context) {
    final typeId = _carpet.carpetTypeId;
    final width = _carpet.widthM;
    final length = _carpet.lengthM;
    final sqm = _carpet.sqm;

    return Scaffold(
      appBar: AppBar(
        title: const Text('Halı Detayı'),
        actions: [
          IconButton(
            onPressed: _toggleArchive,
            tooltip: _carpet.isActive ? 'Arşivle' : 'Arşivden çıkar',
            icon: Icon(
              _carpet.isActive
                  ? Icons.archive_outlined
                  : Icons.unarchive_outlined,
            ),
          ),
        ],
        bottom: const SheetEdge(),
      ), //widget app bar
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              color: AppColors.headerPanel,
              borderRadius: BorderRadius.circular(24),
            ),
            child: Row(
              children: [
                const CircleAvatar(
                  radius: 28,
                  backgroundColor: Colors.white,
                  child: Icon(Icons.texture, color: AppColors.icon),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: Text(
                    _carpet.name,
                    style: const TextStyle(
                      fontSize: 22,
                      fontWeight: FontWeight.bold,
                      color: Colors.white,
                    ),
                  ),
                ),
              ],
            ),
          ),
          const SizedBox(height: 16),
          _infoRow(
            Icons.category_outlined,
            'Halı türü',
            typeId == null ? '-' : (_typeNames[typeId] ?? '...'),
          ),
          _infoRow(
            Icons.straighten,
            'Ölçüler (en x boy)',
            width == null || length == null
                ? 'Girilmedi'
                : '${formatNumber(width)} x ${formatNumber(length)} m',
          ),
          _infoRow(
            Icons.crop_square,
            'Alan',
            sqm == null ? 'Tesiste ölçülecek' : '${sqm.toStringAsFixed(2)} m²',
          ),
          _infoRow(Icons.palette_outlined, 'Renk', _carpet.color ?? '-'),
          const SizedBox(height: 24),
          const Text(
            'Yıkama Geçmişi',
            style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 8),
          ..._buildHistory(),
        ],
      ),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: FilledButton.icon(
            onPressed: _edit,
            icon: const Icon(Icons.edit_outlined),
            label: const Text('Düzenle'),
          ),
        ),
      ),
    );
  }

  List<Widget> _buildHistory() {
    final history = _history;
    if (_historyError != null) return [Text(_historyError!)];
    if (history == null) {
      return [const Center(child: CircularProgressIndicator())];
    }
    if (history.isEmpty) {
      return [const Text('Bu halı henüz hiç yıkatılmadı.')];
    }
    return [
      for (final entry in history)
        Card(
          child: ListTile(
            leading: const Icon(
              Icons.local_laundry_service_outlined,
              color: AppColors.icon,
            ),
            title: Text(entry.companyName),
            subtitle: Text(
              [
                '${entry.order.statusText}  •  ${entry.order.dateText}',
                if (entry.measuredSqm != null)
                  'Tesiste ölçülen: ${entry.measuredSqm!.toStringAsFixed(2)} m²',
                if (entry.stainCount > 0) '${entry.stainCount} leke bildirildi',
                if (entry.price != null) 'Fiyat: ${formatPrice(entry.price!)}',
              ].join('\n'),
            ),
            isThreeLine: true,
            trailing: const Icon(Icons.chevron_right),
            onTap: () => Navigator.of(context).push(
              MaterialPageRoute(
                builder: (_) => OrderDetailScreen(order: entry.order),
              ),
            ),
          ),
        ),
    ];
  }

  Widget _infoRow(IconData icon, String label, String value) {
    return Card(
      child: ListTile(
        leading: Icon(icon, color: AppColors.icon),
        title: Text(value),
        subtitle: Text(label),
      ),
    );
  }
}
