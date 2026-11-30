import 'package:material_ui/material_ui.dart';

import '../models/order.dart';
import '../services/api_service.dart';
import 'order_detail_screen.dart';
import '../theme.dart';
import '../widgets/notification_bell.dart';
import '../widgets/soft.dart';

class OrderListScreen extends StatefulWidget {
  const OrderListScreen({super.key});

  @override
  State<OrderListScreen> createState() => _OrderListScreenState();
}

class _OrderListScreenState extends State<OrderListScreen> {
  late Future<List<Order>> _ordersFuture;

  @override
  void initState() {
    super.initState();
    _ordersFuture = api.getMyOrders();
  }

  Future<void> _refresh() async {
    setState(() {
      _ordersFuture = api.getMyOrders();
    });
    await _ordersFuture;
  }

  @override
  Widget build(BuildContext context) {
    return FormPage(
      topBar: false,
      title: 'Siparişlerim',
      action: const NotificationBell(),
      onRefresh: _refresh,
      children: [
        const SizedBox(height: 12),
        FutureBuilder<List<Order>>(
          future: _ordersFuture,
          builder: (context, snapshot) {
            if (snapshot.connectionState == ConnectionState.waiting) {
              return const PageMessage(child: CircularProgressIndicator());
            }
            if (snapshot.hasError) {
              return PageMessage(
                child: TextButton(
                  onPressed: _refresh,
                  child: const Text('Siparişler yüklenemedi. Tekrar dene'),
                ),
              );
            }

            final orders = snapshot.data!;
            if (orders.isEmpty) {
              return const PageMessage(
                child: Text(
                  'Henüz siparişiniz yok.\nFirmalar sekmesinden sipariş verin.',
                  textAlign: TextAlign.center,
                ),
              );
            }

            return Column(
              children: [for (final order in orders) _buildOrder(order)],
            );
          },
        ),
      ],
    );
  }

  Widget _buildOrder(Order order) {
    return Card(
      child: ListTile(
        contentPadding: const EdgeInsets.symmetric(horizontal: 16, vertical: 6),
        title: Text('Sipariş #${order.id}', style: headingStyle),
        subtitle: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('${order.itemCount} halı  •  ${order.dateText}'),
            Text(
              order.statusText,
              style: const TextStyle(
                color: AppColors.deep,
                fontWeight: FontWeight.w600,
              ),
            ),
          ],
        ),
        trailing: const Icon(Icons.chevron_right),
        onTap: () async {
          await Navigator.of(context).push(
            MaterialPageRoute(builder: (_) => OrderDetailScreen(order: order)),
          );
          _refresh();
        },
      ),
    );
  }
}
