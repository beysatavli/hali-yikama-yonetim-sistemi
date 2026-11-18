import 'package:material_ui/material_ui.dart';

import '../services/api_service.dart';
import '../models/order.dart';
import '../models/user.dart';
import '../theme.dart';
import 'carpet_list_screen.dart';
import 'login_screen.dart';
import 'order_detail_screen.dart';
import 'vendor_list_screen.dart';
import 'order_list_screen.dart';

typedef ProfileSummary = ({
  int carpets,
  int orders,
  List<Order> active,
  Map<int, String> vendorNames,
});

class HomeScreen extends StatefulWidget {
  //stateful because the selected tab changes
  final AppUser user;

  const HomeScreen({super.key, required this.user});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  int _selectedTab =
      0; //holds which tab is open [firmalar, siparislerim, profil]

  Future<ProfileSummary>? _summary;

  Future<ProfileSummary> _loadSummary() async {
    final carpets = await api.getMyCarpets();
    final orders = await api.getMyOrders();
    final vendors = await api.getVendors();
    return (
      carpets: carpets.length,
      orders: orders.length,
      active: orders.where((order) => !order.isFinished).toList(),
      vendorNames: {
        for (final vendor in vendors) vendor.id: vendor.companyName,
      },
    );
  }

  Future<void> _openOrder(Order order) async {
    await Navigator.of(
      context,
    ).push(MaterialPageRoute(builder: (_) => OrderDetailScreen(order: order)));
    if (!mounted) return;
    setState(() => _summary = _loadSummary());
  }

  Future<void> _confirmLogout() async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Çıkış yapılsın mı?'),
        content: const Text(
          'Tekrar girmek için telefon ve şifreniz gerekecek.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Çıkış Yap'),
          ),
        ],
      ),
    );
    if (yes != true) return;

    await api.logout();
    if (!mounted) return;
    Navigator.of(
      context,
    ).pushReplacement(MaterialPageRoute(builder: (_) => const LoginScreen()));
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      //list of the three widgets, one per tab
      VendorListScreen(userName: widget.user.fullName),
      const CarpetListScreen(),
      const OrderListScreen(),
      _buildProfile(),
    ];

    const titles = [
      'Firmalar',
      'Halılarım',
      'Siparişlerim',
      'Profil',
    ]; //holds the appbar title for each tab

    return Scaffold(
      appBar: _selectedTab == 0
          ? null
          : AppBar(
              title: Text(titles[_selectedTab]),
              bottom: const SheetEdge(),
            ),
      body: pages[_selectedTab], //picks which tab to show
      bottomNavigationBar: NavigationBar(
        //tab bar at the bottom
        selectedIndex: _selectedTab, //highlights the current tab
        onDestinationSelected: (index) {
          setState(() {
            _selectedTab = index;
            if (index == 3) _summary = _loadSummary();
          });
        }, //when a tab is tapped flutter gives you its index to store for setState to redraw the new page
        destinations: const [
          //tab buttons
          NavigationDestination(icon: Icon(Icons.store), label: 'Firmalar'),
          NavigationDestination(icon: Icon(Icons.texture), label: 'Halılarım'),
          NavigationDestination(
            icon: Icon(Icons.receipt_long),
            label: 'Siparişlerim',
          ),
          NavigationDestination(icon: Icon(Icons.person), label: 'Profil'),
        ],
      ),
    );
  }

  Widget _buildProfile() {
    final user = widget.user;
    final initials = user.fullName
        .split(' ')
        .where((part) => part.isNotEmpty)
        .map((part) => part[0])
        .take(2)
        .join();

    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.symmetric(vertical: 28, horizontal: 16),
            child: Column(
              children: [
                CircleAvatar(
                  radius: 44,
                  backgroundColor: AppColors.green,
                  child: Text(
                    initials,
                    style: const TextStyle(
                      fontSize: 32,
                      fontWeight: FontWeight.bold,
                      color: Colors.white,
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                Text(
                  user.fullName,
                  style: const TextStyle(
                    fontSize: 22,
                    fontWeight: FontWeight.bold,
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 8),
        FutureBuilder(
          future: _summary,
          builder: (context, snapshot) {
            final summary = snapshot.data;
            String count(int? value) => value == null ? '–' : '$value';
            return Column(
              crossAxisAlignment: CrossAxisAlignment.stretch,
              children: [
                Card(
                  child: Row(
                    children: [
                      _buildStat(count(summary?.carpets), 'Kayıtlı Halılar', 1),
                      Container(width: 1, height: 40, color: Colors.black12),
                      _buildStat(count(summary?.orders), 'Sipariş', 2),
                    ],
                  ),
                ),
                if (summary != null) ...[
                  const SizedBox(height: 8),
                  _buildActiveOrders(summary.active, summary.vendorNames),
                ],
              ],
            );
          },
        ),
        const SizedBox(height: 8),
        Card(
          child: Column(
            children: [
              _buildInfoRow(Icons.phone_outlined, 'Telefon', user.phoneNumber),
              const Divider(height: 1, indent: 72, endIndent: 16),
              _buildInfoRow(Icons.mail_outline, 'E-posta', user.email ?? '-'),
            ],
          ),
        ),
        const SizedBox(height: 24),
        OutlinedButton.icon(
          icon: const Icon(Icons.logout),
          label: const Text('Çıkış Yap'),
          onPressed: _confirmLogout,
        ),
      ],
    );
  }

  Widget _buildStat(String value, String label, int tab) {
    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(20),
        onTap: () => setState(() => _selectedTab = tab),
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 16),
          child: Column(
            children: [
              Text(
                value,
                style: const TextStyle(
                  fontSize: 24,
                  fontWeight: FontWeight.bold,
                  color: AppColors.green,
                ),
              ),
              const SizedBox(height: 4),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Text(label, style: const TextStyle(color: Colors.black54)),
                  const Icon(
                    Icons.chevron_right,
                    size: 18,
                    color: Colors.black54,
                  ),
                ],
              ),
            ],
          ),
        ),
      ),
    );
  }

  Widget _buildActiveOrders(List<Order> orders, Map<int, String> vendorNames) {
    return Card(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          const Padding(
            padding: EdgeInsets.fromLTRB(16, 14, 16, 4),
            child: Text(
              'Devam eden siparişler',
              style: TextStyle(fontWeight: FontWeight.bold),
            ),
          ),
          if (orders.isEmpty)
            const Padding(
              padding: EdgeInsets.fromLTRB(16, 4, 16, 16),
              child: Text(
                'Devam eden siparişiniz yok.',
                style: TextStyle(color: Colors.black54),
              ),
            ),
          for (final order in orders)
            ListTile(
              dense: true,
              title: Text('Sipariş #${order.id}'),
              subtitle: Text(vendorNames[order.vendorId] ?? 'Firma'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => _openOrder(order),
            ),
        ],
      ),
    );
  }

  Widget _buildInfoRow(IconData icon, String label, String value) {
    return ListTile(
      leading: CircleAvatar(
        backgroundColor: AppColors.green.withValues(alpha: 0.15),
        child: Icon(icon, color: AppColors.green),
      ),
      title: Text(
        label,
        style: const TextStyle(fontSize: 13, color: Colors.black54),
      ),
      subtitle: Text(
        value,
        style: const TextStyle(fontSize: 16, color: Colors.black87),
      ),
    );
  }
}
