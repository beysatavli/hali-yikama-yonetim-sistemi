import 'package:material_ui/material_ui.dart';
import 'package:qr_flutter/qr_flutter.dart';

import '../models/order.dart';

Future<void> showTrackingQr(BuildContext context, OrderItem item) {
  return showDialog<void>(
    context: context,
    builder: (dialogContext) => AlertDialog(
      title: Text(item.name),
      content: SizedBox(
        width: 240,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            QrImageView(data: item.trackingQr, size: 220),
            const SizedBox(height: 8),
            Text(
              'Takip kodu: ${item.shortCode}',
              style: const TextStyle(fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 8),
            const Text(
              'Firma halınıza bu kodu taşıyan bir etiket takar. '
              'Halınızı teslim alırken etiketteki kodla karşılaştırabilirsiniz.',
              textAlign: TextAlign.center,
              style: TextStyle(fontSize: 12, color: Colors.black54),
            ),
          ],
        ),
      ),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(dialogContext),
          child: const Text('Kapat'),
        ),
      ],
    ),
  );
}
