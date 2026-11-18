import 'package:material_ui/material_ui.dart';

import '../services/api_service.dart';
import '../models/user.dart';
import '../theme.dart';
import 'carpet_list_screen.dart';
import 'login_screen.dart';
import 'vendor_list_screen.dart';
import 'order_list_screen.dart';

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
          setState(() => _selectedTab = index);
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
          onPressed: () async {
            await api.logout();
            if (!mounted) return;
            Navigator.of(context).pushReplacement(
              MaterialPageRoute(builder: (_) => const LoginScreen()),
            );
          },
        ),
      ],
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
