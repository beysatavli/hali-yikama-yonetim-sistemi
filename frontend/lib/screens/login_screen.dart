import 'package:material_ui/material_ui.dart';

import '../services/api_service.dart';
import 'home_screen.dart';
import 'register_screen.dart';
import '../theme.dart';

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});

  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _phoneController = TextEditingController(); // connects to a text box and lets you read what the user typed through
  final _passwordController = TextEditingController();
  final _api = api; //screen's connection to the server

  bool _loading = false; // true while waiting for the server
  String? _error; // holds error message to show

  Future<void> _login() async {
    setState(() {
      _loading = true;
      _error = null;
    });

    try {
      final user = await _api.login(
        //calls the service
        _phoneController.text.trim(),
        _passwordController.text,
      );
      if (!mounted) return; //checks if the widget is still in the widget tree
      Navigator.of(context).pushReplacement(
        MaterialPageRoute(builder: (_) => HomeScreen(user: user)),
      ); //navigator manages the stack of screens, pushReplacement replaces the current screen with the new one (backbutton won't return to login screen)
    } on ApiException catch (e) {
      //wrong password, not registered
      setState(() => _error = e.message);
    } catch (e) {
      // catches anything else
      setState(() => _error = 'Sunucuya baglanilamadi.');
    } finally {
      // runs whether it worked or failed, spinner always turns off
      if (mounted) setState(() => _loading = false);
    } //try-catch closed
  } //future closed

  @override
  void dispose() {
    //runs when the screen is removed
    _phoneController.dispose(); //controllers use memory, clean them up here
    _passwordController.dispose();
    super.dispose(); // lets the parent class clean up too
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: SafeArea(
        //keep the content inside the safe area of the screen, not under the notch or status bar
        child: Padding(
          // adds # of pixels of space on all sides
          padding: const EdgeInsets.all(24),
          child: Column(
            //stacks widgets vertically
            mainAxisAlignment:
                MainAxisAlignment.center, // centers the column vertically
            crossAxisAlignment: CrossAxisAlignment
                .stretch, // makes the widgets fill the width of the column
            children: [
              const Text(
                'Hali Yikama',
                textAlign: TextAlign.center,
                style: TextStyle(
                  fontSize: 30,
                  fontWeight: FontWeight.bold,
                  color: AppColors.green,
                ),
              ),

              const SizedBox(height: 30), //empty space between widgets
              TextField(
                //text input box
                controller: _phoneController, // links it to _phoneController
                keyboardType: TextInputType.phone, //shows the number keyboard
                decoration: const InputDecoration(
                  //gives it a label and borders
                  labelText: 'Telefon Numarasi',
                  prefixIcon: Icon(Icons.phone_outlined),
                ),
              ), // textfield closed

              const SizedBox(height: 15),
              TextField(
                controller: _passwordController,
                obscureText: true, //hides the password as the user types
                decoration: const InputDecoration(
                  labelText: 'Sifre',
                  prefixIcon: Icon(Icons.lock_outline),
                ),
              ), // textfield closed

              const SizedBox(height: 15),
              if (_error !=
                  null) //only adds the error text widget if _error is not null
                Text(_error!, style: const TextStyle(color: Colors.red)),
              const SizedBox(height: 15),
              FilledButton(
                onPressed: _loading ? null : _login, // a ? b : c means if a then b, else c. while loading onpressed is null which disables the button so it cant be pressed again
                child:
                    _loading //shows a spinner while waiting for the server, else shows the text
                    ? const SizedBox(
                        height: 20,
                        width: 20,
                        child: CircularProgressIndicator(strokeWidth: 2),
                      )
                    : const Text('Giris Yap'),
              ),
              const SizedBox(height: 8),
              TextButton(
                onPressed: _loading
                    ? null
                    : () => Navigator.of(context).push(
                        MaterialPageRoute(
                          builder: (_) => const RegisterScreen(),
                        ),
                      ),
                child: const Text('Hesabin yok mu? Kayit ol'),
              ),
            ], //children closed
          ),
        ),
      ), // safe area closed
    ); // scaffold closed
  } // widget build closed
}
