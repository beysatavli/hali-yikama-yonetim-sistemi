import 'package:material_ui/material_ui.dart';

import '../models/carpet.dart';
import '../services/api_service.dart';
import 'carpet_detail_screen.dart';
import 'carpet_form_screen.dart';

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
    return Scaffold(
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _openForm,
        icon: const Icon(Icons.add),
        label: const Text('Halı Ekle'),
      ),
      body: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(12, 12, 12, 0),
            child: FilterChip(
              label: const Text('Arşivdekileri göster'),
              selected: _showArchived,
              onSelected: (selected) {
                _showArchived = selected;
                _refresh();
              },
            ),
          ),
          Expanded(child: _buildList()),
        ],
      ),
    );
  }

  Widget _buildList() {
    return FutureBuilder<List<Carpet>>(
      future: _carpetsFuture,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snapshot.hasError) {
          return Center(
            child: TextButton(
              onPressed: _refresh,
              child: const Text('Halılar yüklenemedi. Tekrar dene.'),
            ),
          );
        }

        final carpets = snapshot.data!;
        if (carpets.isEmpty) {
          return const Center(
            child: Text('Henüz halı eklemediniz.', textAlign: TextAlign.center),
          );
        }

        return ListView.builder(
          padding: const EdgeInsets.fromLTRB(12, 12, 12, 88),
          itemCount: carpets.length,
          itemBuilder: (context, index) {
            final carpet = carpets[index];
            final size = carpet.sqm == null
                ? 'Ölçü girilmedi'
                : '${carpet.widthM} x ${carpet.lengthM} m • ${carpet.sqm!.toStringAsFixed(2)} m²';
            return Card(
              color: carpet.isActive ? null : Colors.grey.shade200,
              child: ListTile(
                leading: CircleAvatar(
                  child: Icon(
                    carpet.isActive ? Icons.texture : Icons.archive_outlined,
                  ),
                ),
                title: Text(carpet.name),
                subtitle: Text(carpet.isActive ? size : 'Arşivde  •  $size'),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => _openDetail(carpet),
              ),
            );
          },
        );
      },
    );
  }
}
