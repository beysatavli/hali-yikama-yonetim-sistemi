import 'package:material_ui/material_ui.dart';

import '../models/campaign.dart';
import '../services/api_service.dart';
import '../theme.dart';

class CampaignList extends StatefulWidget {
  final int vendorId;
  final ValueChanged<Campaign>? onPick;

  const CampaignList({super.key, required this.vendorId, this.onPick});

  @override
  State<CampaignList> createState() => _CampaignListState();
}

class _CampaignListState extends State<CampaignList> {
  late final Future<List<Campaign>> _campaignsFuture = api.getCampaigns(
    widget.vendorId,
  );

  @override
  Widget build(BuildContext context) {
    final onPick = widget.onPick;
    return FutureBuilder<List<Campaign>>(
      future: _campaignsFuture,
      builder: (context, snapshot) {
        if (snapshot.hasError) return const Text('Kampanyalar yüklenemedi.');
        final campaigns = snapshot.data;
        if (campaigns == null) return const LinearProgressIndicator();
        if (campaigns.isEmpty) return const Text('Şu an aktif kampanya yok.');
        return Column(
          children: [
            for (final campaign in campaigns)
              ListTile(
                contentPadding: EdgeInsets.zero,
                leading: const Icon(Icons.local_offer, color: AppColors.green),
                title: Text('${campaign.name}  •  ${campaign.discountText}'),
                subtitle: Text(
                  [?campaign.description, campaign.conditionText].join('\n'),
                ),
                trailing: onPick == null
                    ? null
                    : const Icon(Icons.chevron_right),
                onTap: onPick == null ? null : () => onPick(campaign),
              ),
          ],
        );
      },
    );
  }
}

class CampaignSheet extends StatefulWidget {
  final int vendorId;

  const CampaignSheet({super.key, required this.vendorId});

  @override
  State<CampaignSheet> createState() => _CampaignSheetState();
}

class _CampaignSheetState extends State<CampaignSheet> {
  final _codeController = TextEditingController();

  @override
  void dispose() {
    _codeController.dispose();
    super.dispose();
  }

  void _useCode() {
    final code = _codeController.text.trim();
    if (code.isEmpty) return;
    Navigator.pop(context, CampaignChoice(code: code));
  }

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: EdgeInsets.fromLTRB(
        16,
        16,
        16,
        16 + MediaQuery.viewInsetsOf(context).bottom,
      ),
      child: SingleChildScrollView(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text(
              'Kampanya seçin',
              style: TextStyle(fontSize: 18, fontWeight: FontWeight.bold),
            ),
            const SizedBox(height: 8),
            CampaignList(
              vendorId: widget.vendorId,
              onPick: (campaign) =>
                  Navigator.pop(context, CampaignChoice(id: campaign.id)),
            ),
            const Divider(height: 32),
            TextField(
              controller: _codeController,
              decoration: const InputDecoration(labelText: 'Kampanya kodu'),
              textCapitalization: TextCapitalization.characters,
              onSubmitted: (_) => _useCode(),
            ),
            const SizedBox(height: 12),
            FilledButton(onPressed: _useCode, child: const Text('Kodu uygula')),
          ],
        ),
      ),
    );
  }
}
