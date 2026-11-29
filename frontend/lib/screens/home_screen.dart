import 'package:material_ui/material_ui.dart';

import '../models/user.dart';
import '../theme.dart';
import '../widgets/notification_bell.dart';
import 'carpet_list_screen.dart';
import 'vendor_list_screen.dart';
import 'profile_screen.dart';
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
  late AppUser _user = widget.user;

  @override
  Widget build(BuildContext context) {
    final pages = [
      //list of the three widgets, one per tab
      VendorListScreen(userName: _user.fullName),
      const CarpetListScreen(),
      const OrderListScreen(),
      ProfileScreen(
        user: _user,
        onUserChanged: (user) => setState(() => _user = user),
        onOpenTab: (tab) => setState(() => _selectedTab = tab),
      ),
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
              actions: [
                Padding(
                  padding: const EdgeInsets.only(right: 8),
                  child: NotificationBell(key: ValueKey(_selectedTab)),
                ),
              ],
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
          NavigationDestination(
            icon: Icon(Icons.store_outlined),
            selectedIcon: Icon(Icons.store),
            label: 'Firmalar',
          ),
          NavigationDestination(
            icon: Icon(Icons.layers_outlined),
            selectedIcon: Icon(Icons.layers),
            label: 'Halılarım',
          ),
          NavigationDestination(
            icon: Icon(Icons.receipt_long_outlined),
            selectedIcon: Icon(Icons.receipt_long),
            label: 'Siparişlerim',
          ),
          NavigationDestination(
            icon: Icon(Icons.person_outline),
            selectedIcon: Icon(Icons.person),
            label: 'Profil',
          ),
        ],
      ),
    );
  }
}
