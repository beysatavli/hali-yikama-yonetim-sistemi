import 'package:material_ui/material_ui.dart';

import '../models/order.dart';
import '../models/user.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/notification_channels.dart';
import '../widgets/support_card.dart';
import 'address_list_screen.dart';
import 'login_screen.dart';
import 'order_detail_screen.dart';
import 'password_screen.dart';
import 'profile_edit_screen.dart';

// MOVED from home_screen.dart lines 13–18
typedef ProfileSummary = ({
  int carpets,
  int addresses,
  int orders,
  List<Order> active,
  Map<int, String> vendorNames,
});

// NEW
class ProfileScreen extends StatefulWidget {
  final AppUser user;
  final ValueChanged<int> onOpenTab;
  final ValueChanged<AppUser> onUserChanged;

  const ProfileScreen({
    super.key,
    required this.user,
    required this.onOpenTab,
    required this.onUserChanged,
  });
  @override
  State<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends State<ProfileScreen> {
  late Future<ProfileSummary> _summary;

  @override
  void initState() {
    super.initState();
    _summary = _loadSummary();
  }

  Future<ProfileSummary> _loadSummary() async {
    final carpets = await api.getMyCarpets();
    final orders = await api.getMyOrders();
    final vendors = await api.getVendors();
    final addresses = await api.getAddresses();
    return (
      carpets: carpets.length,
      addresses: addresses.length,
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

  Future<void> _openAddresses() async {
    await Navigator.of(context)
        .push(MaterialPageRoute(builder: (_) => const AddressListScreen()));
    if (!mounted) return;
    setState(() => _summary = _loadSummary()); // the count may have changed
  }

  Future<void> _editProfile() async {
    final user = await Navigator.of(context).push<AppUser>(
      MaterialPageRoute(builder: (_) => ProfileEditScreen(user: widget.user)),
    );
    if (user == null || !mounted) return;
    widget.onUserChanged(user);
    _showMessage('Bilgileriniz güncellendi.');
  }

  Future<void> _changePassword() async {
    final changed = await Navigator.of(context)
        .push<bool>(MaterialPageRoute(builder: (_) => const PasswordScreen()));
    if (changed == true && mounted) _showMessage('Şifreniz değiştirildi.');
  }

  void _showMessage(String text) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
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
                  backgroundColor: AppColors.avatar,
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
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      _buildStat(
                        count(summary?.carpets),
                        'Kayıtlı Halılar',
                        () => widget.onOpenTab(1),
                      ),
                      Container(
                        width: 1,
                        height: 40,
                        margin: const EdgeInsets.only(top: 16),
                        color: Colors.black12,
                      ),
                      _buildStat(
                        count(summary?.addresses),
                        'Kayıtlı Adreslerim',
                        _openAddresses,
                      ),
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
              _buildInfoRow(
                Icons.phone_outlined,
                'Telefon',
                user.phoneNumber,
                _editProfile,
              ),
              const Divider(height: 1, indent: 72, endIndent: 16),
              _buildInfoRow(
                Icons.mail_outline,
                'E-posta',
                user.email ?? '-',
                _editProfile,
              ),
              const Divider(height: 1, indent: 72, endIndent: 16),
              _buildActionRow(
                Icons.lock_outline,
                'Şifremi değiştir',
                _changePassword,
              ),
            ],
          ),
        ),
        const SizedBox(height: 8),
        const NotificationChannelsCard(),
        const SupportCard(),
        const SizedBox(height: 24),
        OutlinedButton.icon(
          icon: const Icon(Icons.logout),
          label: const Text('Çıkış Yap'),
          onPressed: _confirmLogout,
        ),
      ],
    );
  }

  Widget _buildStat(String value, String label, VoidCallback onTap) {
    return Expanded(
      child: InkWell(
        borderRadius: BorderRadius.circular(20),
        onTap: onTap,
        child: Padding(
          padding: const EdgeInsets.symmetric(vertical: 16, horizontal: 4),
          child: Column(
            children: [
              Text(
                value,
                style: const TextStyle(
                  fontSize: 24,
                  fontWeight: FontWeight.bold,
                  color: AppColors.highlight,
                ),
              ),
              const SizedBox(height: 4),
              Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  Flexible(
                    child: Text(
                      label,
                      textAlign: TextAlign.center,
                      style: const TextStyle(
                        fontSize: 13,
                        color: Colors.black54,
                      ),
                    ),
                  ),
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
          InkWell(
            borderRadius: BorderRadius.circular(20),
            onTap: () => widget.onOpenTab(2),
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 14, 12, 4),
              child: Row(
                children: [
                  Expanded(
                    child: Text(
                      'Devam eden siparişler (${orders.length})',
                      style: const TextStyle(fontWeight: FontWeight.bold),
                    ),
                  ),
                  const Icon(Icons.chevron_right),
                ],
              ),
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

  Widget _buildActionRow(IconData icon, String label, VoidCallback onTap) {
    return ListTile(
      leading: CircleAvatar(
        backgroundColor: AppColors.iconCircle.withValues(alpha: 0.15),
        child: Icon(icon, color: AppColors.icon),
      ),
      title: Text(label),
      trailing: const Icon(Icons.chevron_right),
      onTap: onTap,
    );
  }

  Widget _buildInfoRow(
    IconData icon,
    String label,
    String value,
    VoidCallback onEdit,
  ) {
    return ListTile(
      leading: CircleAvatar(
        backgroundColor: AppColors.iconCircle.withValues(alpha: 0.15),
        child: Icon(icon, color: AppColors.icon),
      ),
      title: Text(
        label,
        style: const TextStyle(fontSize: 13, color: Colors.black54),
      ),
      subtitle: Text(
        value,
        style: const TextStyle(fontSize: 16, color: Colors.black87),
      ),
      trailing: IconButton(
        onPressed: onEdit,
        tooltip: 'Düzenle',
        icon: const Icon(Icons.edit_outlined, color: AppColors.deep),
      ),
    );
  }
}
