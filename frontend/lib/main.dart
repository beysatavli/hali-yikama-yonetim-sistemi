import 'package:flutter/material.dart';

import 'models/user.dart';

void main() {
  final u = AppUser.fromJson({
    'id': 7,
    'full_name': 'Test',
    'phone_number': '555',
    'email': null,
    'role': 'customer',
  });

  print(u.fullName);

  runApp(const HaliApp()); //building widget
}

class HaliApp extends StatelessWidget {
  //defines the hali app widget
  const HaliApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      //returns the outermost app box
      title: 'Hali Yikama',
      theme: ThemeData(primarySwatch: Colors.blue),
      home: const Scaffold(body: Center(child: Text('Hali Yikama'))),
    );
  }
}
