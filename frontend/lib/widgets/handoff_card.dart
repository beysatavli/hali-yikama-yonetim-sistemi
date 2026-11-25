import 'package:material_ui/material_ui.dart';

import '../models/order.dart';
import '../theme.dart';

class HandoffCard extends StatelessWidget {
  final Order order;
  final bool courierDone;
  final bool busy;
  final ValueChanged<OrderItem> onShowQr;
  final VoidCallback onConfirm;

  const HandoffCard({
    super.key,
    required this.order,
    required this.courierDone,
    required this.busy,
    required this.onShowQr,
    required this.onConfirm,
  });

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              courierDone ? 'Teslimi onaylayın' : 'Kurye yolda',
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
            ),
            const SizedBox(height: 8),
            if (courierDone) ...[
              const Text(
                'Kurye teslimi tamamladı. Halılarınızı aldıysanız onaylayın.',
              ),
              const SizedBox(height: 12),
              FilledButton(
                onPressed: busy ? null : onConfirm,
                child: const Text('Teslim aldım'),
              ),
            ] else ...[
              const Text(
                'Halınızı alırken QR kodunu kuryeye okutun. Her halının kodu ayrıdır.',
              ),
              for (final item in order.items)
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  leading: const Icon(Icons.qr_code_2, color: AppColors.green),
                  title: Text(item.name),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => onShowQr(item),
                ),
            ],
          ],
        ),
      ),
    );
  }
}
