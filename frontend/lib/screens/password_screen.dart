import 'package:material_ui/material_ui.dart';

import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/soft.dart';

class PasswordScreen extends StatefulWidget {
  const PasswordScreen({super.key});

  @override
  State<PasswordScreen> createState() => _PasswordScreenState();
}

class _PasswordScreenState extends State<PasswordScreen> {
  final _formKey = GlobalKey<FormState>();
  final _currentController = TextEditingController();
  final _newController = TextEditingController();
  final _confirmController = TextEditingController();

  bool _saving = false;
  String? _error;

  @override
  void dispose() {
    _currentController.dispose();
    _newController.dispose();
    _confirmController.dispose();
    super.dispose();
  }

  Future<void> _save() async {
    if (!_formKey.currentState!.validate()) return;
    setState(() {
      _saving = true;
      _error = null;
    });

    try {
      await api.changePassword(_currentController.text, _newController.text);
      if (mounted) Navigator.of(context).pop(true);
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
        title: 'Şifre değiştir',
        children: [
          _buildField(
            _currentController,
            'Mevcut şifre',
            (value) => value.isEmpty ? 'Mevcut şifrenizi yazın.' : null,
          ),
          _buildField(
            _newController,
            'Yeni şifre',
            (value) =>
                value.length < 6 ? 'Şifre en az 6 karakter olmalı.' : null,
          ),
          _buildField(
            _confirmController,
            'Yeni şifre (tekrar)',
            (value) =>
                value != _newController.text ? 'Şifreler aynı değil.' : null,
          ),
          if (_error != null) ...[
            const SizedBox(height: 12),
            Text(_error!, style: const TextStyle(color: AppColors.error)),
          ],
          const SizedBox(height: 24),
          FilledButton(
            onPressed: _saving ? null : _save,
            child: const Text('Şifreyi Değiştir'),
          ),
        ],
      ),
    );
  }

  Widget _buildField(
    TextEditingController controller,
    String label,
    String? Function(String) check,
  ) {
    return LabeledField(
      label: label,
      child: TextFormField(
        controller: controller,
        obscureText: true,
        validator: (value) => check(value ?? ''),
      ),
    );
  }
}
