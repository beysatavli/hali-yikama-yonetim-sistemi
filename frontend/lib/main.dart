import 'package:flutter/material.dart';

import 'screens/login_screen.dart';

void main() {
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
      debugShowCheckedModeBanner:
          false, //hides the red debug ribbon in the corner
      theme: ThemeData(
        colorScheme: ColorScheme.fromSeed(seedColor: Colors.blue),
      ),
      home: const LoginScreen(), //sets the home screen to login screen
    );
  }
}
