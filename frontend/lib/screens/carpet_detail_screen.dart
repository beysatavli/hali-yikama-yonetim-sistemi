import 'package:material_ui/material_ui.dart';

import '../models/carpet.dart';
import '../models/passport.dart';
import '../models/quote.dart' show formatNumber, formatPrice;
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/reminder_card.dart';
import '../widgets/soft.dart';
import 'carpet_ai_screen.dart';
import 'carpet_form_screen.dart';
import 'order_detail_screen.dart';

class CarpetDetailScreen extends StatefulWidget {
  final Carpet carpet;

  const CarpetDetailScreen({super.key, required this.carpet});

  @override
  State<CarpetDetailScreen> createState() => _CarpetDetailScreenState();
}

class _CarpetDetailScreenState extends State<CarpetDetailScreen> {
  late Carpet _carpet;
  Map<int, String> _typeNames = {};
  List<PassportEntry>? _history;
  String? _historyError;

  @override
  void initState() {
    super.initState();
    _carpet = widget.carpet;
    _loadTypes();
    _loadHistory();
  }

  Future<void> _loadTypes() async {
    try {
      final types = await api.getCarpetTypes();
      if (mounted) {
        setState(() {
          _typeNames = {for (final type in types) type.id: type.name};
        });
      }
    } catch (e) {
      // the type name is only extra information, the screen works without it
    }
  }

  Future<void> _loadHistory() async {
    try {
      final history = await api.getCarpetPassport(_carpet.id);
      if (mounted) setState(() => _history = history);
    } catch (e) {
      if (mounted) {
        setState(() => _historyError = 'Yıkama geçmişi yüklenemedi.');
      }
    }
  }

  Future<void> _toggleArchive() async {
    final archive = _carpet.isActive;
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: Text(archive ? 'Halıyı arşivle' : 'Arşivden çıkar'),
        content: Text(
          archive
              ? '${_carpet.name} listenizden ve sipariş formundan kalkar. Geçmişi silinmez, istediğiniz zaman geri alabilirsiniz.'
              : '${_carpet.name} tekrar listenizde ve sipariş formunda görünür.',
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: Text(archive ? 'Arşivle' : 'Geri al'),
          ),
        ],
      ),
    );
    if (confirmed != true) return;

    try {
      final updated = await api.setCarpetArchived(_carpet.id, archive);
      if (!mounted) return;
      setState(() => _carpet = updated);
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(
          content: Text(
            archive ? 'Halı arşivlendi.' : 'Halı arşivden çıkarıldı.',
          ),
        ),
      );
    } on ApiException catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(context)
          .showSnackBar(SnackBar(content: Text(e.message)));
    } catch (e) {
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Sunucuya bağlanılamadı.')));
    }
  }

  Future<void> _edit() async {
    final updated = await Navigator.of(context).push<Carpet>(
      MaterialPageRoute(builder: (_) => CarpetFormScreen(carpet: _carpet)),
    );
    if (updated == null) return;
    if (!mounted) return;
    setState(() => _carpet = updated);
    ScaffoldMessenger.of(context).showSnackBar(
      const SnackBar(content: Text('Halı bilgileri güncellendi.')),
    );
  }

  Future<void> _openAi() async {
    final updated = await Navigator.of(context).push<Carpet>(
      MaterialPageRoute(builder: (_) => CarpetAiScreen(carpet: _carpet)),
    );
    if (updated == null || !mounted) return;
    setState(() => _carpet = updated);
  }

  @override
  Widget build(BuildContext context) {
    final typeId = _carpet.carpetTypeId;
    final width = _carpet.widthM;
    final length = _carpet.lengthM;
    final sqm = _carpet.sqm;

    return FormPage(
      overline: _carpet.isActive ? 'Halı' : 'Arşivdeki halı',
      title: _carpet.name,
      action: SoftIconButton(
        icon: _carpet.isActive
            ? Icons.archive_outlined
            : Icons.unarchive_outlined,
        tooltip: _carpet.isActive ? 'Arşivle' : 'Arşivden çıkar',
        onPressed: _toggleArchive,
      ),
      bottomButton: FilledButton.icon(
        onPressed: _edit,
        icon: const Icon(Icons.edit_outlined),
        label: const Text('Düzenle'),
      ),
      children: [
        const SizedBox(height: 16),
        SoftBox(
          child: Column(
            children: [
              _infoRow(
                'Halı türü',
                typeId == null ? '-' : (_typeNames[typeId] ?? '...'),
              ),
              const Divider(height: 1, color: AppColors.pageBackground),
              _infoRow(
                'Ölçüler (en x boy)',
                width == null || length == null
                    ? 'Girilmedi'
                    : '${formatNumber(width)} x ${formatNumber(length)} m',
              ),
              const Divider(height: 1, color: AppColors.pageBackground),
              _infoRow(
                'Alan',
                sqm == null
                    ? 'Tesiste ölçülecek'
                    : '${sqm.toStringAsFixed(2)} m²',
              ),
              const Divider(height: 1, color: AppColors.pageBackground),
              _infoRow('Renk', _carpet.color ?? '-'),
              const Divider(height: 1, color: AppColors.pageBackground),
              _infoRow('Doku', _carpet.texture ?? '-'),
            ],
          ),
        ),
        if (_carpet.isActive) ...[
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _openAi,
            icon: const Icon(Icons.auto_awesome_outlined),
            label: const Text('Fotoğrafla tanıt (yapay zekâ)'),
          ),
        ],
        const SizedBox(height: 12),
        ReminderCard(carpetId: _carpet.id, archived: !_carpet.isActive),
        const SectionHeading('Yıkama geçmişi'),
        const SizedBox(height: 8),
        ..._buildHistory(),
      ],
    );
  }

  List<Widget> _buildHistory() {
    final history = _history;
    if (_historyError != null) return [Text(_historyError!)];
    if (history == null) {
      return [const Center(child: CircularProgressIndicator())];
    }
    if (history.isEmpty) {
      return [const Text('Bu halı henüz hiç yıkatılmadı.')];
    }
    return [
      for (final entry in history)
        Card(
          child: ListTile(
            title: Text(entry.companyName),
            subtitle: Text(
              [
                '${entry.order.statusText}  •  ${entry.order.dateText}',
                if (entry.measuredSqm != null)
                  'Tesiste ölçülen: ${entry.measuredSqm!.toStringAsFixed(2)} m²',
                if (entry.stainCount > 0) '${entry.stainCount} leke bildirildi',
                if (entry.price != null) 'Fiyat: ${formatPrice(entry.price!)}',
                if (entry.paidAmount != null)
                  'Ödendi: ${formatPrice(entry.paidAmount!)} (siparişin tamamı)',
              ].join('\n'),
            ),
            isThreeLine: true,
            trailing: const Icon(Icons.chevron_right),
            onTap: () => Navigator.of(context).push(
              MaterialPageRoute(
                builder: (_) => OrderDetailScreen(order: entry.order),
              ),
            ),
          ),
        ),
    ];
  }

  // one line of the info box: gray label on the left, value on the right
  Widget _infoRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 14),
      child: Row(
        children: [
          Text(label, style: const TextStyle(color: Colors.black54)),
          const SizedBox(width: 12),
          Expanded(child: Text(value, textAlign: TextAlign.end)),
        ],
      ),
    );
  }
}
