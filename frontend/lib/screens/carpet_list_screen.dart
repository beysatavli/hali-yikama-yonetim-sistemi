import 'package:material_ui/material_ui.dart';

import '../models/carpet.dart';
import '../services/api_service.dart';
import 'carpet_detail_screen.dart';
import 'carpet_form_screen.dart';
import '../widgets/notification_bell.dart';
import '../widgets/soft.dart';

class CarpetListScreen extends StatefulWidget {
  const CarpetListScreen({super.key});

  @override
  State<CarpetListScreen> createState() => _CarpetListScreenState();
}

class _CarpetListScreenState extends State<CarpetListScreen> {
  late Future<List<Carpet>> _carpetsFuture;
  bool _showArchived = false;

  @override
  void initState() {
    super.initState();
    _carpetsFuture = api.getMyCarpets(includeArchived: _showArchived);
  }

  void _refresh() {
    setState(() {
      _carpetsFuture = api.getMyCarpets(includeArchived: _showArchived);
    });
  }

  Future<void> _openForm() async {
    final added = await Navigator.of(
      context,
    ).push<Carpet>(MaterialPageRoute(builder: (_) => const CarpetFormScreen()));
    if (added != null) _refresh();
  }

  Future<void> _openDetail(Carpet carpet) async {
    await Navigator.of(context).push(
      MaterialPageRoute(builder: (_) => CarpetDetailScreen(carpet: carpet)),
    );
    _refresh();
  }

  @override
  Widget build(BuildContext context) {
    return FormPage(
      topBar: false,
      title: 'Halılarım',
      action: const NotificationBell(),
      bottomButton: FilledButton.icon(
        onPressed: _openForm,
        icon: const Icon(Icons.add),
        label: const Text('Halı Ekle'),
      ),
      children: [
        const SizedBox(height: 12),
        Align(
          alignment: Alignment.centerLeft,
          child: FilterChip(
            label: const Text('Arşivdekileri göster'),
            selected: _showArchived,
            onSelected: (selected) {
              _showArchived = selected;
              _refresh();
            },
          ),
        ),
        const SizedBox(height: 8),
        _buildList(),
      ],
    );
  }

  Widget _buildList() {
    return FutureBuilder<List<Carpet>>(
      future: _carpetsFuture,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const PageMessage(child: CircularProgressIndicator());
        }
        if (snapshot.hasError) {
          return PageMessage(
            child: TextButton(
              onPressed: _refresh,
              child: const Text('Halılar yüklenemedi. Tekrar dene.'),
            ),
          );
        }

        final carpets = snapshot.data!;
        if (carpets.isEmpty) {
          return const PageMessage(child: Text('Henüz halı eklemediniz.'));
        }

        return Column(
          children: [for (final carpet in carpets) _buildCarpet(carpet)],
        );
      },
    );
  }

  Widget _buildCarpet(Carpet carpet) {
    final size = carpet.sqm == null
        ? 'Ölçü girilmedi'
        : '${carpet.widthM} x ${carpet.lengthM} m • ${carpet.sqm!.toStringAsFixed(2)} m²';
    return Card(
      color: carpet.isActive ? null : Colors.grey.shade200,
      child: ListTile(
        title: Text(carpet.name, style: headingStyle),
        subtitle: Text(carpet.isActive ? size : 'Arşivde  •  $size'),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => _openDetail(carpet),
      ),
    );
  }
}
