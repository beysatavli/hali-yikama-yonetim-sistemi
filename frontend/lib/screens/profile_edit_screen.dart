import 'package:material_ui/material_ui.dart';

import '../models/user.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/soft.dart';

class ProfileEditScreen extends StatefulWidget {
  final AppUser user;

  const ProfileEditScreen({super.key, required this.user});

  @override
  State<ProfileEditScreen> createState() => _ProfileEditScreenState();
}

class _ProfileEditScreenState extends State<ProfileEditScreen> {
  final _formKey = GlobalKey<FormState>();
  late final _nameController = TextEditingController(
    text: widget.user.fullName,
  );
  late final _phoneController = TextEditingController(
    text: widget.user.phoneNumber,
  );
  late final _emailController = TextEditingController(text: widget.user.email);

  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _nameController.dispose();
    _phoneController.dispose();
    _emailController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });

    final email = _emailController.text.trim();
    try {
      final user = await api.updateProfile(
        fullName: _nameController.text.trim(),
        phoneNumber: _phoneController.text.replaceAll(' ', ''),
        email: email.isEmpty ? null : email,
      );
      if (mounted) Navigator.of(context).pop(user);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Form(
      key: _formKey,
      child: FormPage(
        title: 'Bilgilerim',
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
              decoration: const InputDecoration(
                helperText: 'Bir sonraki girişte bu numarayı kullanın.',
              ),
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
                if (email.isNotEmpty &&
                    !RegExp(r'^[^\s@]+@[^\s@]+$').hasMatch(email)) {
                  return 'Geçerli bir e-posta girin.';
                }
                return null;
              },
            ),
          ),
          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: const TextStyle(color: AppColors.error)),
          ],
          const SizedBox(height: 24),
          FilledButton(
            onPressed: _saving ? null : _save,
            child: const Text('Kaydet'),
          ),
        ],
      ),
    );
  }
}
