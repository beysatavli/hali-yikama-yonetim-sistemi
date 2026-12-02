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
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      // catches anything else
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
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
      body: Stack(
        //puts its children on top of each other
        children: [
          Positioned.fill(
            //makes a stack child cover the whole stack/full screen
            child: Image.asset(
              'assets/images/login_header.jpg',
              fit: BoxFit.cover, //makes the image fit the entire screen without stretching
            ),
          ),
          SafeArea(
            child: Center(
              child: SingleChildScrollView(
                //keeping the card in place
                padding: const EdgeInsets.all(24),
                child: Card(
                  color: Colors.white.withValues(alpha: 0.85),
                  elevation: 12,
                  shape: RoundedRectangleBorder(
                    borderRadius: BorderRadius.circular(28),
                  ),
                  child: Padding(
                    padding: const EdgeInsets.fromLTRB(24, 32, 24, 16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        const Text(
                          'Halı Yıkama',
                          textAlign: TextAlign.center,
                          style: TextStyle(
                            fontSize: 36,
                            fontWeight: FontWeight.bold,
                            color: AppColors.title,
                          ),
                        ),
                        const SizedBox(height: 6),
                        const Row(
                          children: [
                            Expanded(child: Divider(color: AppColors.divider)),
                            Padding(
                              padding: EdgeInsets.symmetric(horizontal: 10),
                              child: Text(
                                'HİZMET PLATFORMU',
                                style: TextStyle(
                                  fontSize: 12,
                                  letterSpacing: 3,
                                  color: AppColors.title,
                                ),
                              ),
                            ),
                            Expanded(child: Divider(color: AppColors.divider)),
                          ],
                        ),
                        const SizedBox(height: 32),
                        TextField(
                          controller: _phoneController,
                          keyboardType: TextInputType.phone,
                          decoration: const InputDecoration(
                            labelText: 'Telefon Numarası',
                            prefixIcon: Icon(Icons.phone_outlined),
                          ),
                        ),
                        const SizedBox(height: 15),
                        TextField(
                          controller: _passwordController,
                          obscureText: true,
                          decoration: const InputDecoration(
                            labelText: 'Şifre',
                            prefixIcon: Icon(Icons.lock_outline),
                          ),
                        ),
                        if (_error != null) ...[
                          const SizedBox(height: 12),
                          Text(
                            _error!,
                            style: const TextStyle(color: Colors.red),
                          ),
                        ],
                        const SizedBox(height: 24),
                        FilledButton.icon(
                          onPressed: _loading ? null : _login,
                          iconAlignment: IconAlignment.end,
                          icon: _loading
                              ? const SizedBox(
                                  height: 20,
                                  width: 20,
                                  child: CircularProgressIndicator(
                                    strokeWidth: 2,
                                  ),
                                )
                              : const Icon(Icons.arrow_forward),
                          label: const Text('Giriş Yap'),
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
                          child: const Text('Hesabın yok mu? Kayıt ol'),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ),
          ),
        ],
      ),
    );
  }
}
