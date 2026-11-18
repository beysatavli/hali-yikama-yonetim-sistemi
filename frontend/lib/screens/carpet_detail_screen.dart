import 'package:material_ui/material_ui.dart';

import '../models/carpet.dart';
import '../models/quote.dart' show formatNumber;
import '../services/api_service.dart';
import '../theme.dart';
import 'carpet_form_screen.dart';

class CarpetDetailScreen extends StatefulWidget {
  final Carpet carpet;

  const CarpetDetailScreen({super.key, required this.carpet});

  @override
  State<CarpetDetailScreen> createState() => _CarpetDetailScreenState();
}

class _CarpetDetailScreenState extends State<CarpetDetailScreen> {
  late Carpet _carpet;
  Map<int, String> _typeNames = {};

  @override
  void initState() {
    super.initState();
    _carpet = widget.carpet;
    _loadTypes();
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
        bottom: const SheetEdge(),
      ), //widget app bar
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Container(
            padding: const EdgeInsets.all(20),
            decoration: BoxDecoration(
              color: AppColors.green,
              borderRadius: BorderRadius.circular(24),
            ),
            child: Row(
              children: [
                const CircleAvatar(
                  radius: 28,
                  backgroundColor: Colors.white,
                  child: Icon(Icons.texture, color: AppColors.green),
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

  Widget _infoRow(IconData icon, String label, String value) {
    return Card(
      child: ListTile(
        leading: Icon(icon, color: AppColors.green),
        title: Text(value),
        subtitle: Text(label),
      ),
    );
  }
}
