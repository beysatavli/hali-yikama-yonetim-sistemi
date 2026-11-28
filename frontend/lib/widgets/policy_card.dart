import 'package:material_ui/material_ui.dart';

import '../models/order_policy.dart';
import '../theme.dart';

class PolicyCard extends StatelessWidget {
  final OrderPolicies policies;
  final bool busy;
  final VoidCallback onAcceptTerms;
  final ValueChanged<bool> onPhotoChanged;
  final ValueChanged<bool> onAiChanged;

  const PolicyCard({
    super.key,
    required this.policies,
    required this.busy,
    required this.onAcceptTerms,
    required this.onPhotoChanged,
    required this.onAiChanged,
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
              'Hizmet Koşulları',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
            ),
            const SizedBox(height: 8),
            Text(policies.termsText),
            const SizedBox(height: 12),
            if (policies.termsAccepted)
              const Row(
                children: [
                  Icon(Icons.check_circle, color: AppColors.green),
                  SizedBox(width: 8),
                  Text('Kabul ettiniz'),
                ],
              )
            else
              FilledButton(
                onPressed: busy ? null : onAcceptTerms,
                child: const Text('Okudum, kabul ediyorum'),
              ),
            const Divider(height: 32),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Fotoğraf saklama izni'),
              subtitle: Text(policies.photoText),
              value: policies.photoAllowed,
              onChanged: busy ? null : onPhotoChanged,
            ),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Yapay zekâ ile fotoğraf analizi'),
              subtitle: Text(policies.aiText),
              value: policies.aiAllowed,
              onChanged: busy ? null : onAiChanged,
            ),
          ],
        ),
      ),
    );
  }
}
