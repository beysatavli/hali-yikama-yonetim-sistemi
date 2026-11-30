import 'dart:typed_data';

import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../models/evidence.dart';
import '../models/ai_analysis.dart';
import '../models/order.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/photo_tile.dart';
import 'damage_form_screen.dart';
import '../widgets/soft.dart';

class CarpetEvidenceScreen extends StatefulWidget {
  final OrderItem item;
  final bool canReport;
  final bool photoAllowed;
  final bool aiAllowed;

  const CarpetEvidenceScreen({
    super.key,
    required this.item,
    required this.canReport,
    required this.photoAllowed,
    required this.aiAllowed,
  });

  @override
  State<CarpetEvidenceScreen> createState() => _CarpetEvidenceScreenState();
}

class _CarpetEvidenceScreenState extends State<CarpetEvidenceScreen> {
  CarpetEvidence? _evidence;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final evidence = await api.getEvidence(widget.item.id);
      if (mounted) setState(() => _evidence = evidence);
    } catch (e) {
      if (mounted) setState(() => _error = 'Kayıtlar yüklenemedi.');
    }
  }

  Future<void> _doAction(Future<void> Function() action) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action();
      await _load();
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _addPhoto() async {
    final source = await showModalBottomSheet<ImageSource>(
      context: context,
      builder: (sheetContext) => SafeArea(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            ListTile(
              leading: const Icon(Icons.photo_camera_outlined),
              title: const Text('Fotoğraf çek'),
              onTap: () => Navigator.pop(sheetContext, ImageSource.camera),
            ),
            ListTile(
              leading: const Icon(Icons.photo_library_outlined),
              title: const Text('Galeriden seç'),
              onTap: () => Navigator.pop(sheetContext, ImageSource.gallery),
            ),
          ],
        ),
      ),
    );
    if (source == null) return;

    Uint8List bytes;
    try {
      final file = await ImagePicker().pickImage(
        source: source,
        maxWidth: 1920,
        maxHeight: 1920,
        imageQuality: 85,
      );
      if (file == null) return;
      bytes = await file.readAsBytes();
    } catch (e) {
      if (mounted) setState(() => _error = 'Kamera veya galeri açılamadı.');
      return;
    }

    if (!mounted) return;
    final caption = await _confirmPhoto(bytes);
    if (caption == null) return;
    await _doAction(() => api.uploadPhoto(widget.item.id, bytes, caption));
  }

  Future<String?> _confirmPhoto(Uint8List bytes) {
    var caption = '';
    return showDialog<String>(
      context: context,
      builder: (dialogContext) => AlertDialog(
        title: const Text('Fotoğraf yüklensin mi?'),
        content: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              ClipRRect(
                borderRadius: BorderRadius.circular(12),
                child: Image.memory(bytes, height: 200),
              ),
              const SizedBox(height: 16),
              TextField(
                decoration: const InputDecoration(
                  labelText: 'Not (isteğe bağlı)',
                ),
                maxLength: 200,
                onChanged: (value) => caption = value,
              ),
              const Text(
                'Yüklenen fotoğraf silinemez.',
                style: TextStyle(fontSize: 12, color: Colors.black54),
              ),
            ],
          ),
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.pop(dialogContext),
            child: const Text('Vazgeç'),
          ),
          FilledButton(
            onPressed: () => Navigator.pop(dialogContext, caption.trim()),
            child: const Text('Yükle'),
          ),
        ],
      ),
    );
  }

  Future<void> _addDamage() async {
    final damage = await Navigator.of(context).push<DamageDraft>(
      MaterialPageRoute(
        builder: (_) => DamageFormScreen(carpetName: widget.item.name),
      ),
    );
    if (damage == null) return;
    await _doAction(() => api.addDamage(widget.item.id, damage));
  }

  Future<void> _analyze(CarpetPhoto photo) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final analysis = await api.analyzePhoto(photo.id);
      if (!mounted) return;
      final apply = await showDialog<bool>(
        context: context,
        builder: (dialogContext) => AlertDialog(
          title: const Text('Yapay Zekâ Analizi'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text(analysis.summary),
              for (final finding in analysis.findings)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text(finding.text),
                ),
              if (analysis.typeLabel != null)
                Padding(
                  padding: const EdgeInsets.only(top: 12),
                  child: Text('Tür tahmini: ${analysis.typeLabel}'),
                ),
              if (analysis.texture != null)
                Padding(
                  padding: const EdgeInsets.only(top: 8),
                  child: Text('Doku: ${analysis.texture}'),
                ),
              const SizedBox(height: 12),
              const Text(
                'Bu bir tahmindir. Kesin bilgi firmanın tesisteki kontrolünden sonra belli olur.',
                style: TextStyle(fontSize: 12, color: Colors.black54),
              ),
            ],
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.pop(dialogContext, false),
              child: const Text('Kapat'),
            ),
            if (analysis.hasSuggestion)
              TextButton(
                onPressed: () => Navigator.pop(dialogContext, true),
                child: const Text('Halı kartına uygula'),
              ),
          ],
        ),
      );
      if (apply == true) await _applySuggestion(photo, analysis);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _applySuggestion(CarpetPhoto photo, AiAnalysis analysis) async {
    int? typeId;
    if (analysis.typeCode != null) {
      final types = await api.getCarpetTypes();
      typeId = types
          .where((type) => type.code == analysis.typeCode)
          .firstOrNull
          ?.id;
    }
    if (typeId == null && analysis.texture == null) {
      throw ApiException('Önerilen tür katalogda bulunamadı.');
    }
    await api.applyAnalysisToCarpet(
      photo.id,
      analysis.id,
      carpetTypeId: typeId,
      texture: analysis.texture,
    );
    if (!mounted) return;
    ScaffoldMessenger.of(context)
        .showSnackBar(const SnackBar(content: Text('Halı kartı güncellendi.')));
  }

  Future<void> _link(CarpetPhoto photo) async {
    final choices = _evidence!.observations
        .where((observation) => observation.source == 'customer')
        .toList();
    if (choices.isEmpty) {
      setState(() => _error = 'Önce bir leke veya hasar bildirin.');
      return;
    }

    final chosen = await showDialog<Observation>(
      context: context,
      builder: (dialogContext) => SimpleDialog(
        title: const Text('Fotoğraf neyi gösteriyor?'),
        children: [
          for (final observation in choices)
            SimpleDialogOption(
              onPressed: () => Navigator.pop(dialogContext, observation),
              child: Text(
                '${observation.isStain ? 'Leke' : 'Hasar'}: ${observation.label}',
              ),
            ),
        ],
      ),
    );
    if (chosen == null) return;
    await _doAction(() => api.linkPhoto(photo.id, chosen));
  }

  @override
  Widget build(BuildContext context) {
    final evidence = _evidence;

    return FormPage(
      overline: 'Fotoğraf ve hasar',
      title: widget.item.name,
      children: [
        if (_error != null)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: Text(_error!, style: const TextStyle(color: Colors.red)),
          ),
        if (_busy) const LinearProgressIndicator(),
        if (evidence == null && _error == null)
          const Center(child: CircularProgressIndicator()),
        if (evidence != null) ...[
          _sectionTitle('Fotoğraflar'),
          PhotoGrid(
            photos: evidence.photos,
            analyzeAction: (photo) =>
                widget.aiAllowed ? () => _analyze(photo) : null,
            linkAction: (photo) => widget.canReport && photo.phase == 'customer'
                ? () => _link(photo)
                : null,
          ),
          if (widget.canReport && widget.photoAllowed)
            _addButton('Fotoğraf ekle', Icons.add_a_photo_outlined, _addPhoto),
          if (widget.canReport && !widget.photoAllowed)
            const Padding(
              padding: EdgeInsets.only(top: 8),
              child: Text(
                'Fotoğraf eklemek için sipariş ekranında fotoğraf saklama iznini açın.',
                style: TextStyle(fontSize: 12, color: Colors.black54),
              ),
            ),
          const SizedBox(height: 24),
          _sectionTitle('Lekeler ve Hasarlar'),
          if (evidence.observations.isEmpty)
            const Text('Leke veya hasar bildirilmedi.'),
          for (final observation in evidence.observations)
            Card(
              child: ListTile(
                leading: Icon(
                  observation.isStain
                      ? Icons.water_drop_outlined
                      : Icons.report_problem_outlined,
                  color: AppColors.deep,
                ),
                title: Text(observation.label),
                subtitle: Text(
                  '${observation.sourceText}  •  ${evidence.photoCount(observation)} fotoğraf',
                ),
              ),
            ),
          if (widget.canReport)
            _addButton('Hasar bildir', Icons.add, _addDamage),
          if (!widget.canReport)
            const Padding(
              padding: EdgeInsets.only(top: 16),
              child: Text(
                'Bu siparişe artık yeni kayıt eklenemez.',
                style: TextStyle(fontSize: 12, color: Colors.black54),
              ),
            ),
        ],
      ],
    );
  }

  Widget _sectionTitle(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: SectionHeading(text),
    );
  }

  Widget _addButton(String label, IconData icon, VoidCallback onPressed) {
    return Align(
      alignment: Alignment.centerRight,
      child: TextButton.icon(
        onPressed: _busy ? null : onPressed,
        icon: Icon(icon),
        label: Text(label),
      ),
    );
  }
}
