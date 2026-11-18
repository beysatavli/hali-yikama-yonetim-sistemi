import 'package:flutter/material.dart';
import 'admin/admin_panel.dart';

void main() {
  runApp(const MyApp());
}

class MyApp extends StatelessWidget {
  const MyApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      debugShowCheckedModeBanner: false,
      title: 'Halı Yıkama Yönetim Sistemi',
      home: const AdminPanel(),
    );
  }
}
