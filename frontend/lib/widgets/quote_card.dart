import 'package:material_ui/material_ui.dart';

import '../models/quote.dart';
import '../theme.dart';

class QuoteCard extends StatelessWidget {
  final Quote quote;
  final bool canDecide;
  final bool busy;
  final VoidCallback onAccept;
  final VoidCallback onReject;
  final String title;
  final VoidCallback? onShowEvidence;
  final VoidCallback? onCampaign;

  const QuoteCard({
    super.key,
    required this.quote,
    required this.canDecide,
    required this.busy,
    required this.onAccept,
    required this.onReject,
    this.title = 'Kesin Fiyat Teklifi',
    this.onShowEvidence,
    this.onCampaign,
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
              title,
              style: const TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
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
            if (quote.campaignDiscount != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 10),
                child: Row(
                  children: [
                    const Expanded(child: Text('Kampanya indirimi')),
                    Text(
                      '-${formatPrice(quote.campaignDiscount!)}',
                      style: const TextStyle(color: AppColors.highlight),
                    ),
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
                    color: AppColors.highlight,
                  ),
                ),
              ],
            ),
            if (onShowEvidence != null)
              Align(
                alignment: Alignment.centerLeft,
                child: TextButton.icon(
                  onPressed: onShowEvidence,
                  icon: const Icon(Icons.photo_library_outlined),
                  label: const Text('Kontrol fotoğrafları ve kanıtlar'),
                ),
              ),
            const SizedBox(height: 16),
            if (canDecide && onCampaign != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: OutlinedButton.icon(
                  onPressed: busy ? null : onCampaign,
                  icon: const Icon(Icons.local_offer_outlined),
                  label: const Text('Kampanya kullan'),
                ),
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
                    color: AppColors.icon,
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
