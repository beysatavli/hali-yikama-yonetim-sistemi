import 'package:material_ui/material_ui.dart';

import '../models/estimate.dart';
import '../models/quote.dart';
import '../theme.dart';

class EstimateCard extends StatelessWidget {
  final PriceEstimate estimate;
  final List<String> carpetNames;

  const EstimateCard({
    super.key,
    required this.estimate,
    required this.carpetNames,
  });

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'Ön Fiyat',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
            ),
            const SizedBox(height: 12),
            for (final line in estimate.lines)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(line.description),
                          if (line.itemIndex != null)
                            Text(
                              carpetNames[line.itemIndex!],
                              style: const TextStyle(
                                fontSize: 12,
                                color: Colors.black54,
                              ),
                            ),
                        ],
                      ),
                    ),
                    Text(formatPrice(line.lineTotal)),
                  ],
                ),
              ),
            const Divider(),
            Row(
              children: [
                const Expanded(
                  child: Text(
                    'Toplam',
                    style: TextStyle(fontWeight: FontWeight.bold),
                  ),
                ),
                Text(
                  formatPrice(estimate.total),
                  style: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.bold,
                    color: AppColors.highlight,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 8),
            Text(
              'Fiyatı reddederseniz iade ücreti: ${formatPrice(estimate.returnFee)}',
              style: const TextStyle(fontSize: 12, color: Colors.black54),
            ),
            for (final warning in estimate.warnings)
              Padding(
                padding: const EdgeInsets.only(top: 4),
                child: Text(
                  warning,
                  style: const TextStyle(fontSize: 12, color: Colors.black54),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
