import 'package:material_ui/material_ui.dart';

import '../services/api_service.dart';
import '../models/user.dart';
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
      const VendorListScreen(),
      const CarpetListScreen(),
      const OrderListScreen(),
      _buildProfile(),
    ];

    const titles = [
      'Firmalar',
      'Halilarim',
      'Siparislerim',
      'Profil',
    ]; //holds the appbar title for each tab

    return Scaffold(
      appBar: AppBar(title: Text(titles[_selectedTab])),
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
          NavigationDestination(icon: Icon(Icons.texture), label: 'Halilarim'),
          NavigationDestination(
            icon: Icon(Icons.receipt_long),
            label: 'Siparislerim',
          ),
          NavigationDestination(icon: Icon(Icons.person), label: 'Profil'),
        ],
      ),
    );
  }

  Widget _buildProfile() {
    //helper method that builds the profile page (keeps build short and readable)
    return Padding(
      //returns widget (like build)
      padding: const EdgeInsets.all(24),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            widget.user.fullName,
            style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 10),
          Text('Telefon: ${widget.user.phoneNumber}'),
          Text(
            'E-posta: ${widget.user.email ?? '-'}',
          ), //shows a dash if no email
          const SizedBox(height: 25),
          OutlinedButton.icon(
            //bordered button with an icon for logout
            icon: const Icon(Icons.logout),
            label: const Text('Cikis Yap'),
            onPressed: () async {
              await api.logout();
              if (!mounted) return;
              Navigator.of(context).pushReplacement(
                MaterialPageRoute(builder: (_) => const LoginScreen()),
              );
            },
          ),
        ],
      ),
    );
  }
}
