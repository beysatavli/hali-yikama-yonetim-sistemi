import 'package:material_ui/material_ui.dart';

import '../services/api_service.dart';
import '../theme.dart';
import 'home_screen.dart';

class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});

  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  final _formKey = GlobalKey<FormState>();
  final _nameController = TextEditingController();
  final _phoneController = TextEditingController();
  final _emailController = TextEditingController();
  final _passwordController = TextEditingController();
  final _confirmController = TextEditingController();

  bool _hidePassword = true;
  bool _loading = false;
  String? _error;

  @override
  void dispose() {
    _nameController.dispose();
    _phoneController.dispose();
    _emailController.dispose();
    _passwordController.dispose();
    _confirmController.dispose();
    super.dispose();
  }

  Future<void> _register() async {
    if (!_formKey.currentState!.validate()) return;

    setState(() {
      _loading = true;
      _error = null;
    });

    final phone = _phoneController.text.replaceAll(' ', '');
    final email = _emailController.text.trim();

    try {
      await api.register(
        fullName: _nameController.text.trim(),
        phoneNumber: phone,
        email: email.isEmpty ? null : email,
        password: _passwordController.text,
      );
      final user = await api.login(phone, _passwordController.text);
      if (!mounted) return;
      Navigator.of(context).pushAndRemoveUntil(
        MaterialPageRoute(builder: (_) => HomeScreen(user: user)),
        (route) => false,
      );
    } on ApiException catch (e) {
      setState(() => _error = e.message);
    } catch (e) {
      setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Hesap Oluştur'),
        bottom: const SheetEdge(),
      ), // widget app bar
      body: Form(
        key: _formKey,
        child: ListView(
          padding: const EdgeInsets.all(24),
          children: [
            TextFormField(
              controller: _nameController,
              decoration: const InputDecoration(
                labelText: 'Ad Soyad',
                prefixIcon: Icon(Icons.person_outline),
              ),
              validator: (value) => (value ?? '').trim().length < 2
                  ? 'Ad soyad en az 2 harf olmalı.'
                  : null,
            ),
            const SizedBox(height: 15),
            TextFormField(
              controller: _phoneController,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(
                labelText: 'Telefon Numarası',
                hintText: '05xx xxx xx xx',
                prefixIcon: Icon(Icons.phone_outlined),
              ),
              validator: (value) {
                final phone = (value ?? '').replaceAll(' ', '');
                if (!RegExp(r'^\d{10,11}$').hasMatch(phone)) {
                  return 'Geçerli bir telefon numarası girin.';
                }
                return null;
              },
            ),
            const SizedBox(height: 15),
            TextFormField(
              controller: _emailController,
              keyboardType: TextInputType.emailAddress,
              decoration: const InputDecoration(
                labelText: 'E-posta (isteğe bağlı)',
                prefixIcon: Icon(Icons.mail_outline),
              ),
              validator: (value) {
                final email = (value ?? '').trim();
                if (email.isNotEmpty && !email.contains('@')) {
                  return 'Geçerli bir e-posta girin.';
                }
                return null;
              },
            ),
            const SizedBox(height: 15),
            TextFormField(
              controller: _passwordController,
              obscureText: _hidePassword,
              decoration: InputDecoration(
                labelText: 'Şifre',
                prefixIcon: const Icon(Icons.lock_outline),
                suffixIcon: IconButton(
                  icon: Icon(
                    _hidePassword ? Icons.visibility : Icons.visibility_off,
                    color: AppColors.green,
                  ),
                  onPressed: () =>
                      setState(() => _hidePassword = !_hidePassword),
                ),
              ),
              validator: (value) => (value ?? '').length < 6
                  ? 'Şifre en az 6 karakter olmalı.'
                  : null,
            ),
            const SizedBox(height: 15),
            TextFormField(
              controller: _confirmController,
              obscureText: _hidePassword,
              decoration: const InputDecoration(
                labelText: 'Şifre (tekrar)',
                prefixIcon: Icon(Icons.lock_outline),
              ),
              validator: (value) => value != _passwordController.text
                  ? 'Şifreler aynı değil.'
                  : null,
            ),
            const SizedBox(height: 15),
            if (_error != null)
              Text(_error!, style: const TextStyle(color: Colors.red)),
            const SizedBox(height: 15),
            FilledButton(
              onPressed: _loading ? null : _register,
              child: _loading
                  ? const SizedBox(
                      height: 20,
                      width: 20,
                      child: CircularProgressIndicator(strokeWidth: 2),
                    )
                  : const Text('Kayıt Ol'),
            ),
            const SizedBox(height: 8),
            TextButton(
              onPressed: _loading ? null : () => Navigator.of(context).pop(),
              child: const Text(
                'Zaten hesabın var mı? Giriş yap',
                style: TextStyle(color: AppColors.green),
              ),
            ),
          ],
        ),
      ),
    );
  }
}
