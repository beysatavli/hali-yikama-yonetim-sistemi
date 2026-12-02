import 'package:material_ui/material_ui.dart';

import '../models/reminder.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'soft.dart';

class ReminderCard extends StatefulWidget {
  final int carpetId;
  final bool archived;

  const ReminderCard({
    super.key,
    required this.carpetId,
    required this.archived,
  });

  @override
  State<ReminderCard> createState() => _ReminderCardState();
}

class _ReminderCardState extends State<ReminderCard> {
  MaintenanceReminder? _reminder;
  bool _loaded = false;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final reminder = await api.getReminder(widget.carpetId);
      if (mounted) {
        setState(() {
          _reminder = reminder;
          _loaded = true;
        });
      }
    } catch (e) {
      if (mounted) setState(() => _loaded = true);
    }
  }

  Future<void> _run(Future<void> Function() action) async {
    setState(() => _busy = true);
    try {
      await action();
    } on ApiException catch (e) {
      _showMessage(e.message);
    } catch (e) {
      _showMessage('Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _save(int months) => _run(() async {
    final reminder = await api.saveReminder(widget.carpetId, months);
    if (mounted) setState(() => _reminder = reminder);
  });

  Future<void> _pause() => _run(() async {
    await api.pauseReminder(widget.carpetId);
    await _load();
  });

  void _showMessage(String text) {
    if (!mounted) return;
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
  }

  String get _subtitle {
    final reminder = _reminder;
    if (!_loaded) return 'Yükleniyor...';
    if (widget.archived) return 'Arşivdeki halıya hatırlatma kurulamaz.';
    if (reminder == null || !reminder.isActive) {
      return 'Kapalı. Açarsanız yıkama zamanı gelince bildirim alırsınız.';
    }
    return 'Her ${reminder.intervalMonths} ayda bir  •  Sonraki: ${reminder.nextText}';
  }

  @override
  Widget build(BuildContext context) {
    final reminder = _reminder;
    final isOn = reminder != null && reminder.isActive && !widget.archived;
    final canChange = _loaded && !_busy && !widget.archived;

    return SoftBox(
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SwitchListTile(
            contentPadding: EdgeInsets.zero,
            secondary: const Icon(Icons.event_repeat, color: AppColors.brand),
            title: const Text('Yıkama hatırlatması'),
            subtitle: Text(_subtitle),
            value: isOn,
            onChanged: canChange
                ? (value) =>
                      value ? _save(reminder?.intervalMonths ?? 6) : _pause()
                : null,
          ),
          if (isOn)
            Padding(
              padding: const EdgeInsets.only(bottom: 12),
              child: Wrap(
                spacing: 8,
                runSpacing: 8,
                children: [
                  for (final months in reminderIntervals)
                    ChoiceChip(
                      label: Text('$months ay'),
                      selected: reminder.intervalMonths == months,
                      onSelected: canChange ? (_) => _save(months) : null,
                    ),
                ],
              ),
            ),
        ],
      ),
    );
  }
}
