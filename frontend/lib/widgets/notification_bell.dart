import 'package:material_ui/material_ui.dart';

import '../screens/notification_list_screen.dart';
import '../services/api_service.dart';
import '../theme.dart';

class NotificationBell extends StatefulWidget {
  const NotificationBell({super.key});

  @override
  State<NotificationBell> createState() => _NotificationBellState();
}

class _NotificationBellState extends State<NotificationBell> {
  int _unread = 0;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final unread = await api.getNotifications(unreadOnly: true);
      if (mounted) setState(() => _unread = unread.length);
    } catch (e) {
      // the number is only extra information, the bell works without it
    }
  }

  Future<void> _open() async {
    await Navigator.of(
      context,
    ).push(MaterialPageRoute(builder: (_) => const NotificationListScreen()));
    await _load();
  }

  @override
  Widget build(BuildContext context) {
    return IconButton(
      onPressed: _open,
      tooltip: 'Bildirimler',
      style: IconButton.styleFrom(
        backgroundColor: AppColors.cardBackground,
        foregroundColor: AppColors.brand,
      ),
      icon: Badge(
        isLabelVisible: _unread > 0,
        label: Text('$_unread'),
        child: const Icon(Icons.notifications_outlined),
      ),
    );
  }
}
