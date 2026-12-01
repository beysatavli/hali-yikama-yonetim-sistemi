import 'package:material_ui/material_ui.dart';

import '../services/api_service.dart';
import '../theme.dart';
import 'home_screen.dart';
import '../widgets/soft.dart';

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
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Form(
      key: _formKey,
      child: FormPage(
        title: 'Hesap oluştur',
        children: [
          LabeledField(
            label: 'Ad Soyad',
            child: TextFormField(
              controller: _nameController,
              validator: (value) => (value ?? '').trim().length < 2
                  ? 'Ad soyad en az 2 harf olmalı.'
                  : null,
            ),
          ),
          LabeledField(
            label: 'Telefon Numarası',
            child: TextFormField(
              controller: _phoneController,
              keyboardType: TextInputType.phone,
              decoration: const InputDecoration(hintText: '05xx xxx xx xx'),
              validator: (value) {
                final phone = (value ?? '').replaceAll(' ', '');
                if (!RegExp(r'^\d{10,11}$').hasMatch(phone)) {
                  return 'Geçerli bir telefon numarası girin.';
                }
                return null;
              },
            ),
          ),
          LabeledField(
            label: 'E-posta (isteğe bağlı)',
            child: TextFormField(
              controller: _emailController,
              keyboardType: TextInputType.emailAddress,
              validator: (value) {
                final email = (value ?? '').trim();
                if (email.isNotEmpty && !email.contains('@')) {
                  return 'Geçerli bir e-posta girin.';
                }
                return null;
              },
            ),
          ),
          LabeledField(
            label: 'Şifre',
            child: TextFormField(
              controller: _passwordController,
              obscureText: _hidePassword,
              decoration: InputDecoration(
                suffixIcon: IconButton(
                  icon: Icon(
                    _hidePassword ? Icons.visibility : Icons.visibility_off,
                    color: AppColors.deep,
                  ),
                  onPressed: () =>
                      setState(() => _hidePassword = !_hidePassword),
                ),
              ),
              validator: (value) => (value ?? '').length < 6
                  ? 'Şifre en az 6 karakter olmalı.'
                  : null,
            ),
          ),
          LabeledField(
            label: 'Şifre (tekrar)',
            child: TextFormField(
              controller: _confirmController,
              obscureText: _hidePassword,
              validator: (value) => value != _passwordController.text
                  ? 'Şifreler aynı değil.'
                  : null,
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: const TextStyle(color: AppColors.error)),
          ],
          const SizedBox(height: 24),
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
              style: TextStyle(color: AppColors.deep),
            ),
          ),
        ],
      ),
    );
  }
}
