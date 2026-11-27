import 'package:material_ui/material_ui.dart';

import '../models/evidence.dart';
import '../models/order.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/photo_tile.dart';

class QuoteEvidenceScreen extends StatefulWidget {
  final int quoteId;
  final List<OrderItem> items;

  const QuoteEvidenceScreen({
    super.key,
    required this.quoteId,
    required this.items,
  });

  @override
  State<QuoteEvidenceScreen> createState() => _QuoteEvidenceScreenState();
}

class _QuoteEvidenceScreenState extends State<QuoteEvidenceScreen> {
  late Future<Map<int, CarpetEvidence>> _evidenceFuture;

  @override
  void initState() {
    super.initState();
    _evidenceFuture = api.getQuoteEvidence(widget.quoteId);
  }

  String _carpetName(int itemId) {
    for (final item in widget.items) {
      if (item.id == itemId) return item.name;
    }
    return 'Halı';
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Teklif Kanıtları'),
        bottom: const SheetEdge(),
      ),
      body: FutureBuilder<Map<int, CarpetEvidence>>(
        future: _evidenceFuture,
        builder: (context, snapshot) {
          if (snapshot.connectionState == ConnectionState.waiting) {
            return const Center(child: CircularProgressIndicator());
          }
          if (snapshot.hasError) {
            return const Center(child: Text('Kanıtlar yüklenemedi.'));
          }

          return ListView(
            padding: const EdgeInsets.all(16),
            children: [
              const Text(
                'Firmanın tesiste kontrol sırasında kaydettiği fotoğraf, leke ve hasarlar. '
                'Kesin fiyat bunlara göre hazırlandı.',
                style: TextStyle(color: Colors.black54),
              ),
              for (final entry in snapshot.data!.entries) ...[
                const SizedBox(height: 24),
                Text(
                  _carpetName(entry.key),
                  style: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.bold,
                    color: AppColors.green,
                  ),
                ),
                const SizedBox(height: 8),
                PhotoGrid(photos: entry.value.photos),
                const SizedBox(height: 8),
                for (final observation in entry.value.observations)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    leading: Icon(
                      observation.isStain
                          ? Icons.water_drop_outlined
                          : Icons.report_problem_outlined,
                      color: AppColors.green,
                    ),
                    title: Text(observation.label),
                    subtitle: Text(observation.sourceText),
                  ),
              ],
            ],
          );
        },
      ),
    );
  }
}
