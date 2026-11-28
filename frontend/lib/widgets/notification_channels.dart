import 'package:material_ui/material_ui.dart';

import '../services/api_service.dart';
import '../theme.dart';

const notificationChannelNames = {'email': 'E-posta', 'sms': 'SMS'};

class NotificationChannelsCard extends StatefulWidget {
  const NotificationChannelsCard({super.key});

  @override
  State<NotificationChannelsCard> createState() =>
      _NotificationChannelsCardState();
}

class _NotificationChannelsCardState extends State<NotificationChannelsCard> {
  Map<String, bool>? _channels;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final channels = await api.getNotificationChannels();
      if (mounted) setState(() => _channels = channels);
    } catch (e) {
      if (mounted) setState(() => _channels = {});
    }
  }

  Future<void> _toggle(String channel, bool enabled) async {
    setState(() => _busy = true);
    try {
      await api.setNotificationChannel(channel, enabled);
      if (mounted) setState(() => _channels![channel] = enabled);
    } on ApiException catch (e) {
      _showMessage(e.message);
    } catch (e) {
      _showMessage('Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _showMessage(String text) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  @override
  Widget build(BuildContext context) {
    final channels = _channels;
    return Card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Padding(
            padding: EdgeInsets.fromLTRB(16, 16, 16, 4),
            child: Text(
              'Bildirim kanalları',
              style: TextStyle(fontWeight: FontWeight.bold, fontSize: 16),
            ),
          ),
          const Padding(
            padding: EdgeInsets.symmetric(horizontal: 16),
            child: Text(
              'Sipariş haberlerini uygulama dışında da almak için seçin.',
              style: TextStyle(fontSize: 12, color: Colors.black54),
            ),
          ),
          if (channels == null)
            const Padding(
              padding: EdgeInsets.all(16),
              child: LinearProgressIndicator(),
            )
          else if (channels.isEmpty)
            const Padding(
              padding: EdgeInsets.all(16),
              child: Text('Bildirim ayarları yüklenemedi.'),
            )
          else
            for (final entry in notificationChannelNames.entries)
              SwitchListTile(
                secondary: Icon(
                  entry.key == 'email'
                      ? Icons.mail_outline
                      : Icons.sms_outlined,
                  color: AppColors.green,
                ),
                title: Text(entry.value),
                value: channels[entry.key] ?? false,
                onChanged: _busy ? null : (value) => _toggle(entry.key, value),
              ),
        ],
      ),
    );
  }
}
