import 'dart:typed_data';

import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../models/evidence.dart';
import '../models/order.dart';
import '../services/api_service.dart';
import '../theme.dart';
import 'damage_form_screen.dart';

class CarpetEvidenceScreen extends StatefulWidget {
  final OrderItem item;
  final bool canReport;
  final bool photoAllowed;

  const CarpetEvidenceScreen({
    super.key,
    required this.item,
    required this.canReport,
    required this.photoAllowed,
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

  void _openPhoto(CarpetPhoto photo) {
    showDialog<void>(
      context: context,
      builder: (dialogContext) => Dialog(
        clipBehavior: Clip.antiAlias,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Flexible(child: InteractiveViewer(child: _photoImage(photo))),
            Padding(
              padding: const EdgeInsets.all(16),
              child: Text([photo.phaseText, ?photo.caption].join('  •  ')),
            ),
          ],
        ),
      ),
    );
  }

  Widget _photoImage(CarpetPhoto photo, {BoxFit? fit}) {
    return Image.network(
      '${ApiService.baseUrl}${photo.contentPath}',
      headers: api.photoHeaders,
      fit: fit,
      errorBuilder: (context, error, stackTrace) => const Center(
        child: Icon(Icons.broken_image_outlined, color: Colors.black54),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final evidence = _evidence;

    return Scaffold(
      appBar: AppBar(title: Text(widget.item.name), bottom: const SheetEdge()),
      body: ListView(
        padding: const EdgeInsets.all(16),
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
            if (evidence.photos.isEmpty) const Text('Henüz fotoğraf yok.'),
            GridView.count(
              crossAxisCount: 3,
              mainAxisSpacing: 8,
              crossAxisSpacing: 8,
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              children: [
                for (final photo in evidence.photos) _buildThumbnail(photo),
              ],
            ),
            if (widget.canReport && widget.photoAllowed)
              _addButton(
                'Fotoğraf ekle',
                Icons.add_a_photo_outlined,
                _addPhoto,
              ),
            if (widget.canReport && !widget.photoAllowed)
              const Padding(
                padding: EdgeInsets.only(top: 8),
                child: Text(
                  'Fotoğraf eklemek için sipariş ekranında fotoğraf saklama iznini açın.',
                  style: TextStyle(fontSize: 12, color: Colors.black54),
                ),
              ),
            const SizedBox(height: 24),
            _sectionTitle('Hasarlar'),
            if (evidence.damages.isEmpty) const Text('Hasar bildirilmedi.'),
            for (final damage in evidence.damages)
              Card(
                child: ListTile(
                  leading: const Icon(
                    Icons.report_problem_outlined,
                    color: AppColors.green,
                  ),
                  title: Text(damage.typeName),
                  subtitle: Text('${damage.detailText}\n${damage.sourceText}'),
                  isThreeLine: true,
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
      ),
    );
  }

  Widget _sectionTitle(String text) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Text(
        text,
        style: const TextStyle(
          fontSize: 20,
          fontWeight: FontWeight.bold,
          color: AppColors.green,
        ),
      ),
    );
  }

  Widget _buildThumbnail(CarpetPhoto photo) {
    return GestureDetector(
      onTap: () => _openPhoto(photo),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(12),
        child: Stack(
          fit: StackFit.expand,
          children: [
            _photoImage(photo, fit: BoxFit.cover),
            Align(
              alignment: Alignment.bottomCenter,
              child: Container(
                width: double.infinity,
                color: Colors.black54,
                padding: const EdgeInsets.all(4),
                child: Text(
                  photo.phaseText,
                  textAlign: TextAlign.center,
                  style: const TextStyle(color: Colors.white, fontSize: 10),
                ),
              ),
            ),
          ],
        ),
      ),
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
