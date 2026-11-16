import 'package:material_ui/material_ui.dart';

import '../models/order.dart';
import '../services/api_service.dart';
import 'order_detail_screen.dart';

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
    return FutureBuilder<List<Order>>(
      future: _ordersFuture,
      builder: (context, snapshot) {
        if (snapshot.connectionState == ConnectionState.waiting) {
          return const Center(child: CircularProgressIndicator());
        }
        if (snapshot.hasError) {
          return Center(
            child: TextButton(
              onPressed: _refresh,
              child: const Text('Siparisler yuklenemedi. Tekrar dene'),
            ),
          );
        }

        final orders = snapshot.data!;
        if (orders.isEmpty) {
          return const Center(
            child: Text(
              'Henuz siparisiniz yok.\nFirmalar sekmesinden siparis verin.',
              textAlign: TextAlign.center,
            ),
          );
        }

        return RefreshIndicator(
          onRefresh: _refresh,
          child: ListView.builder(
            padding: const EdgeInsets.all(12),
            itemCount: orders.length,
            itemBuilder: (context, index) {
              final order = orders[index];
              return Card(
                child: ListTile(
                  leading: const CircleAvatar(child: Icon(Icons.receipt_long)),
                  title: Text('Siparis #${order.id}'),
                  subtitle: Text(
                    '${order.statusText}\n${order.itemCount} hali  •  ${order.dateText}',
                  ),
                  isThreeLine: true,
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () async {
                    await Navigator.of(context).push(
                      MaterialPageRoute(
                        builder: (_) => OrderDetailScreen(order: order),
                      ),
                    );
                    _refresh();
                  },
                ),
              );
            },
          ),
        );
      },
    );
  }
}
