import 'package:material_ui/material_ui.dart';

import 'theme.dart';
import 'screens/start_screen.dart';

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
      title: 'Halı Yıkama',
      debugShowCheckedModeBanner:
          false, //hides the red debug ribbon in the corner
      theme: buildTheme(),
      home: const StartScreen(), //sets the home screen to start screen
    );
  }
}
