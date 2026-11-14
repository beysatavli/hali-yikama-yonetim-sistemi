import 'package:flutter/material.dart';

import '../models/vendor.dart';
import '../services/api_service.dart';
import 'order_form_screen.dart';

class VendorDetailScreen extends StatefulWidget {
  final Vendor vendor;

  const VendorDetailScreen({
    super.key,
    required this.vendor,
  }); //works like homescreen receiving the user
  //list screen already has the company's details, it passes the whole object
  //name, phone, min order show immediately, only the prices need loadig

  @override
  State<VendorDetailScreen> createState() => _VendorDetailScreenState();
}

class _VendorDetailScreenState extends State<VendorDetailScreen> {
  final _api = api;
  late Future<Map<String, double>> _pricesFuture;

  @override
  void initState() {
    super.initState();
    _pricesFuture = _loadPrices();
  }

  Future<Map<String, double>> _loadPrices() async {
    final types = await _api.getCarpetTypes(); //waits for all carpet types
    final prices = await _api.getVendorPrices(
      widget.vendor.id,
    ); //waits for the company's prices

    final typeNames =
        <int, String>{}; //creates empty map -> keys: id, value: carpet names
    for (final type in types) {
      typeNames[type.id] = type.name;
    }

    final result = <String, double>{}; //maps carpet names to the prices
    for (final price in prices) {
      final name =
          typeNames[price.carpetTypeId] ??
          'Diger'; //fallback in case an id has no matching type
      result[name] = price.pricePerSqm;
    }
    return result;
  }

  @override
  Widget build(BuildContext context) {
    final vendor = widget.vendor;

    return Scaffold(
      appBar: AppBar(title: Text(vendor.companyName)),
      bottomNavigationBar: SafeArea(
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: FilledButton.icon(
            icon: const Icon(Icons.shopping_cart_checkout),
            label: const Text('Siparis Ver'),
            onPressed: () {
              Navigator.of(context).push(
                MaterialPageRoute(
                  builder: (_) => OrderFormScreen(vendor: vendor),
                ),
              );
            },
          ),
        ),
      ),
      body: ListView(
        //plain scrollable column, for a fixed page that might get taller than the screen
        padding: const EdgeInsets.all(15),
        children: [
          Text(
            vendor.companyName,
            style: const TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
          ),
          if (vendor.description != null) ...[
            //... -> spread operator, adds several widgets from a list at once
            const SizedBox(height: 4),
            Text(vendor.description!),
          ],
          const SizedBox(height: 16),
          Row(
            //lays the children horizontally
            children: [
              const Icon(Icons.phone, size: 20),
              const SizedBox(width: 10),
              Text(vendor.phoneNumber),
            ],
          ),
          const SizedBox(height: 8),
          Row(
            children: [
              const Icon(Icons.shopping_bag, size: 18),
              const SizedBox(width: 10),
              Text(
                'Minimum siparis: ${vendor.minimumOrderAmount.toStringAsFixed(0)} TL',
              ),
            ],
          ),
          if (vendor.estimatedServiceDays != null) ...[
            const SizedBox(height: 10),
            Row(
              children: [
                const Icon(Icons.schedule, size: 20),
                const SizedBox(width: 10),
                Text('Tahmini teslim: ${vendor.estimatedServiceDays} gun'),
              ],
            ),
          ],
          const Divider(height: 32), //draws a thin horizontal line with # of pixels of total space around it
          const Text(
            'Fiyatlar (m2 basina)',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 10),
          FutureBuilder<Map<String, double>>(
            //sits inside the listview, so only the price section shows a spinner while the rest of the page is already visible
            future: _pricesFuture,
            builder: (context, snapshot) {
              if (snapshot.connectionState == ConnectionState.waiting) {
                return const Padding(
                  padding: EdgeInsets.all(16),
                  child: Center(child: CircularProgressIndicator()),
                );
              }
              if (snapshot.hasError) {
                return const Text('Fiyatlar yüklenemedi.');
              }

              final prices = snapshot.data!;
              if (prices.isEmpty) {
                return const Text('Bu firma henuz fiyat eklememis.');
              }

              return Column(
                children: [
                  for (final entry in prices.entries) //for loop inside a list of widgets, it makes one row per price
                    ListTile(
                      // prices.entries gives each key-value pair of the map -> entry.key and entry.value
                      contentPadding: EdgeInsets.zero, //removes ListTile's default side padding so that the rows line up with the text above
                      title: Text(entry.key),
                      trailing: Text(
                        '${entry.value.toStringAsFixed(0)} TL',
                        style: const TextStyle(fontWeight: FontWeight.bold),
                      ),
                    ),
                ],
              );
            },
          ),
        ],
      ),
    );
  }
}
