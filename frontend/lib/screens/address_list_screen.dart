import 'package:material_ui/material_ui.dart';

import '../models/address.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'address_form_screen.dart';
import '../widgets/soft.dart';

class AddressListScreen extends StatefulWidget {
  const AddressListScreen({super.key});

  @override
  State<AddressListScreen> createState() => _AddressListScreenState();
}

class _AddressListScreenState extends State<AddressListScreen> {
  late Future<List<Address>> _addressesFuture;

  @override
  void initState() {
    super.initState();
    _addressesFuture = api.getAddresses();
  }

  void _refresh() {
    setState(() {
      _addressesFuture = api.getAddresses();
    });
  }

  Future<void> _openForm([Address? address]) async {
    final saved = await Navigator.of(context).push<Address>(
      MaterialPageRoute(builder: (_) => AddressFormScreen(address: address)),
    );
    if (saved != null && mounted) _refresh();
  }

  Future<void> _delete(Address address) async {
    final yes = await showDialog<bool>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Adres silinsin mi?'),
        content: Text('${address.title}\n${address.fullText}'),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext, false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, true),
            child: const Text('Sil'),
          ),
        ],
      ),
    );
    if (yes != true) return;

    try {
      await api.deleteAddress(address.id);
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(const SnackBar(content: Text('Adres silinemedi.')));
    }
    if (mounted) _refresh();
  }

  @override
  Widget build(BuildContext context) {
    return FormPage(
      title: 'Adreslerim',
      bottomButton: FilledButton.icon(
        onPressed: _openForm,
        icon: const Icon(Icons.add),
        label: const Text('Adres Ekle'),
      ),
      children: [
        const SizedBox(height: 12),
        FutureBuilder<List<Address>>(
          future: _addressesFuture,
          builder: (context, snapshot) {
            if (snapshot.connectionState == ConnectionState.waiting) {
              return const PageMessage(child: CircularProgressIndicator());
            }
            if (snapshot.hasError) {
              return PageMessage(
                child: TextButton(
                  onPressed: _refresh,
                  child: const Text('Adresler yüklenemedi. Tekrar dene.'),
                ),
              );
            }

            final addresses = snapshot.data!;
            if (addresses.isEmpty) {
              return const PageMessage(child: Text('Henüz adres eklemediniz.'));
            }

            return Column(
              children: [
                for (final address in addresses)
                  Card(
                    child: ListTile(
                      leading: Icon(
                        address.isDefault ? Icons.star : Icons.home_outlined,
                        color: AppColors.deep,
                      ),
                      title: Text(address.title, style: headingStyle),
                      subtitle: Text(address.fullText),
                      isThreeLine: true,
                      trailing: IconButton(
                        onPressed: () => _delete(address),
                        icon: const Icon(Icons.delete_outline),
                      ),
                      onTap: () => _openForm(address),
                    ),
                  ),
              ],
            );
          },
        ),
      ],
    );
  }
}
