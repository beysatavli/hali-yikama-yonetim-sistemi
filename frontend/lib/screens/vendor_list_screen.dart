import 'package:flutter/material.dart';

import '../models/vendor.dart';
import '../services/api_service.dart';
import 'vendor_detail_screen.dart';

class VendorListScreen extends StatefulWidget {
  const VendorListScreen({super.key});

  @override
  State<VendorListScreen> createState() => _VendorListScreenState();
}

class _VendorListScreenState extends State<VendorListScreen> {
  final _api = ApiService();
  late Future<List<Vendor>> _vendorsFuture; // late promises dart "I'll give this value before it's used just not on this line". gets its value in initState

  @override
  void initState() {
    // runs once before build when the screen is first created
    super.initState();
    _vendorsFuture = _api.getVendors(); // getVendors is called here instead of build, so that it doesn't send a new request everytime the screen redraws
  }

  @override
  Widget build(BuildContext context) {
    return FutureBuilder<List<Vendor>>(
      //you give a future and it rebuilds the screen automatically as the future progresses
      future: _vendorsFuture,
      builder: ((context, snapshot) {
        //runs everytime the state changes
        if (snapshot.connectionState == ConnectionState.waiting) {
          //still loading so show a spinner
          return const Center(child: CircularProgressIndicator());
        }

        if (snapshot.hasError) {
          //thrown by future, server off or api exception
          return Center(
            child: Column(
              mainAxisSize: MainAxisSize
                  .min, //makes the column only as tall as its children
              children: [
                const Text('Firmalar yüklenemedi.'), //show error
                const SizedBox(height: 10),
                TextButton(
                  // retry button
                  onPressed: () {
                    setState(() {
                      _vendorsFuture = _api.getVendors();
                    });
                  },
                  child: const Text('Tekrar dene'),
                ),
              ],
            ),
          );
        }

        final vendors = snapshot.data!;
        if (vendors.isEmpty) {
          return const Center(child: Text('Henuz firma yok.'));
        }

        return ListView.builder(
          //scrollable list
          padding: const EdgeInsets.all(12),
          itemCount: vendors.length, // # of rows
          itemBuilder: (context, index) {
            //called once for each visible row. only builds rows that are on the screen so stays fast even with more data
            final vendor = vendors[index];
            return Card(
              // white box with rounded corners and a shadow
              child: ListTile(
                //ready made row layout
                leading: const CircleAvatar(
                  child: Icon(Icons.store),
                ), // left icon
                title: Text(vendor.companyName),
                subtitle: Text(vendor.description ?? ''), //smaller gray text under title, ?? means if left side is null, use right side
                trailing: Text(
                  //right side
                  'Min. ${vendor.minimumOrderAmount.toStringAsFixed(0)} TL',
                ),
                onTap: () {
                  //making rows tappable
                  Navigator.of(context).push(
                    //push instead of replace, so the detail page's appbar gets a back arrow to the list
                    MaterialPageRoute(
                      builder: (_) => VendorDetailScreen(
                        vendor: vendor,
                      ), //passes the tapped company
                    ),
                  );
                },
              ),
            );
          },
        );
      }),
    );
  }
}
