import 'package:flutter/material.dart';

import '../models/user.dart';
import 'login_screen.dart';

class HomeScreen extends StatelessWidget {
  final AppUser user;

  const HomeScreen({super.key, required this.user});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Hali Yikama'),
        actions: [
          IconButton(
            icon: const Icon(Icons.logout),
            onPressed: () {
              Navigator.of(context).pushReplacement(
                MaterialPageRoute(builder: (_) => const LoginScreen()),
              );
            },
          ),
        ], // actions closed
      ),
      body: Center(
        child: Text(
          'Hosgeldin, ${user.fullName}!',
          style: const TextStyle(fontSize: 20),
        ),
      ),
    ); // scaffold closed
  } // widget build closed
}
