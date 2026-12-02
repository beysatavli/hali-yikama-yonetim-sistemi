import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import '../models/platform_settings.dart';
import '../services/api_service.dart';
import '../theme.dart';

class SupportCard extends StatefulWidget {
  const SupportCard({super.key});

  @override
  State<SupportCard> createState() => _SupportCardState();
}

class _SupportCardState extends State<SupportCard> {
  late final Future<PlatformSettings> _settingsFuture = api
      .getPlatformSettings();

  Future<void> _copy(String text) async {
    var message = 'Kopyalandı: $text';
    try {
      await Clipboard.setData(ClipboardData(text: text));
    } catch (e) {
      message = 'Kopyalanamadı.';
    }
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(SnackBar(content: Text(message)));
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<PlatformSettings>(
      future: _settingsFuture,
      builder: (context, snapshot) {
        final settings = snapshot.data;
        if (settings == null ||
            (settings.supportPhone.isEmpty && settings.supportEmail.isEmpty)) {
          return const SizedBox.shrink();
        }
        return Padding(
          padding: const EdgeInsets.only(top: 8),
          child: Card(
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                const Padding(
                  padding: EdgeInsets.fromLTRB(16, 14, 16, 4),
                  child: Text(
                    'Destek',
                    style: TextStyle(fontWeight: FontWeight.bold),
                  ),
                ),
                if (settings.supportPhone.isNotEmpty)
                  _buildRow(
                    Icons.support_agent_outlined,
                    settings.supportPhone,
                  ),
                if (settings.supportEmail.isNotEmpty)
                  _buildRow(Icons.alternate_email, settings.supportEmail),
              ],
            ),
          ),
        );
      },
    );
  }

  Widget _buildRow(IconData icon, String value) {
    return ListTile(
      leading: CircleAvatar(
        backgroundColor: AppColors.iconCircle.withValues(alpha: 0.15),
        child: Icon(icon, color: AppColors.icon),
      ),
      title: Text(value),
      trailing: const Icon(Icons.copy, size: 18),
      onTap: () => _copy(value),
    );
  }
}
