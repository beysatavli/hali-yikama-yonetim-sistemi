import 'package:material_ui/material_ui.dart';

import '../models/app_notification.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'order_detail_screen.dart';

const _icons = {
  'order_status': Icons.local_shipping_outlined,
  'appointment': Icons.event_outlined,
  'quote': Icons.request_quote_outlined,
  'payment': Icons.payments_outlined,
  'refund': Icons.undo,
  'complaint': Icons.support_agent_outlined,
  'review': Icons.star_outline,
};

class NotificationListScreen extends StatefulWidget {
  const NotificationListScreen({super.key});

  @override
  State<NotificationListScreen> createState() => _NotificationListScreenState();
}

class _NotificationListScreenState extends State<NotificationListScreen> {
  List<AppNotification>? _notifications;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final notifications = await api.getNotifications();
      if (mounted) {
        setState(() {
          _notifications = notifications;
          _error = null;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _error = 'Bildirimler yüklenemedi.');
    }
  }

  Future<void> _open(AppNotification notification) async {
    try {
      if (!notification.isRead) await api.markNotificationRead(notification.id);
      final orderId = notification.orderId;
      if (orderId != null) {
        final order = await api.getOrder(orderId);
        if (!mounted) return;
        await Navigator.of(context).push(
          MaterialPageRoute(builder: (_) => OrderDetailScreen(order: order)),
        );
      }
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Bildirim açılamadı.')));
    }
    await _load();
  }

  Future<void> _readAll() async {
    final unread = _notifications!.where((n) => !n.isRead).toList();
    try {
      await Future.wait([
        for (final notification in unread)
          api.markNotificationRead(notification.id),
      ]);
    } catch (e) {
      // the list below shows which ones are still unread
    }
    await _load();
  }

  @override
  Widget build(BuildContext context) {
    final notifications = _notifications ?? [];

    return Scaffold(
      appBar: AppBar(
        title: const Text('Bildirimler'),
        bottom: const SheetEdge(),
        actions: [
          if (notifications.any((n) => !n.isRead))
            IconButton(
              onPressed: _readAll,
              tooltip: 'Tümünü okundu say',
              icon: const Icon(Icons.done_all),
            ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          physics: const AlwaysScrollableScrollPhysics(),
          padding: const EdgeInsets.all(16),
          children: [
            if (_error != null)
              Text(_error!, style: const TextStyle(color: Colors.red)),
            if (_notifications == null && _error == null)
              const Center(child: CircularProgressIndicator()),
            if (_notifications != null && notifications.isEmpty)
              const Center(child: Text('Henüz bildiriminiz yok.')),
            for (final notification in notifications) _buildTile(notification),
          ],
        ),
      ),
    );
  }

  Widget _buildTile(AppNotification notification) {
    return Card(
      child: ListTile(
        leading: Icon(
          _icons[notification.type] ?? Icons.notifications_outlined,
          color: AppColors.green,
        ),
        title: Text(
          notification.title,
          style: TextStyle(
            fontWeight: notification.isRead
                ? FontWeight.normal
                : FontWeight.bold,
          ),
        ),
        subtitle: Text(
          '${notification.message}\n${notification.agoText(DateTime.now())}',
        ),
        isThreeLine: true,
        trailing: notification.isRead
            ? null
            : const Icon(Icons.circle, size: 10, color: AppColors.green),
        onTap: () => _open(notification),
      ),
    );
  }
}
