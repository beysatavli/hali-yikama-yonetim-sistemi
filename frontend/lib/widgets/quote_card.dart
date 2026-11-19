import 'package:material_ui/material_ui.dart';

import '../models/quote.dart';
import '../theme.dart';

class QuoteCard extends StatelessWidget {
  final Quote quote;
  final bool canDecide;
  final bool busy;
  final VoidCallback onAccept;
  final VoidCallback onReject;

  const QuoteCard({
    super.key,
    required this.quote,
    required this.canDecide,
    required this.busy,
    required this.onAccept,
    required this.onReject,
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
              'Kesin Fiyat Teklifi',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
            ),
            if (quote.note != null) ...[
              const SizedBox(height: 4),
              Text(quote.note!, style: const TextStyle(color: Colors.black54)),
            ],
            const SizedBox(height: 12),
            for (final item in quote.items)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(item.description),
                          Text(
                            item.amountText,
                            style: const TextStyle(
                              fontSize: 12,
                              color: Colors.black54,
                            ),
                          ),
                        ],
                      ),
                    ),
                    Text(formatPrice(item.lineTotal)),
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
                  formatPrice(quote.totalAmount),
                  style: const TextStyle(
                    fontSize: 20,
                    fontWeight: FontWeight.bold,
                    color: AppColors.green,
                  ),
                ),
              ],
            ),
            const SizedBox(height: 16),
            if (quote.expiresAt != null)
              Text(
                quote.isExpired
                    ? 'Teklifin geçerlilik süresi doldu. Firma ile iletişime geçin.'
                    : 'Son geçerlilik: ${quote.expiresAt!.toLocal()}',
              ),
            if (canDecide)
              Row(
                children: [
                  Expanded(
                    child: OutlinedButton(
                      onPressed: busy ? null : onReject,
                      child: const Text('Reddet'),
                    ),
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: FilledButton(
                      onPressed: busy ? null : onAccept,
                      child: const Text('Onayla'),
                    ),
                  ),
                ],
              )
            else if (quote.decision != null)
              Row(
                children: [
                  Icon(
                    quote.decision == 'accepted'
                        ? Icons.check_circle
                        : Icons.cancel,
                    color: AppColors.green,
                  ),
                  const SizedBox(width: 8),
                  Text(
                    quote.decision == 'accepted'
                        ? 'Fiyatı onayladınız'
                        : 'Fiyatı reddettiniz',
                  ),
                ],
              ),
          ],
        ),
      ),
    );
  }
}
