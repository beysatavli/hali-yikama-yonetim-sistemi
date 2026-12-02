import 'dart:typed_data';

import 'package:image_picker/image_picker.dart';
import 'package:material_ui/material_ui.dart';

import '../models/ai_analysis.dart';
import '../models/carpet.dart';
import '../models/carpet_consent.dart';
import '../services/api_service.dart';
import '../theme.dart';
import '../widgets/soft.dart';

class CarpetAiScreen extends StatefulWidget {
  final Carpet carpet;

  const CarpetAiScreen({super.key, required this.carpet});

  @override
  State<CarpetAiScreen> createState() => _CarpetAiScreenState();
}

class _CarpetAiScreenState extends State<CarpetAiScreen> {
  CarpetConsent? _photoConsent;
  CarpetConsent? _aiConsent;
  bool _agreed = false;
  Uint8List? _bytes;
  int? _photoId;
  AiAnalysis? _analysis;
  bool _busy = true;
  String? _error;

  @override
  void initState() {
    super.initState();
    _loadConsents();
  }

  Future<void> _loadConsents() async {
    try {
      final photo = await api.getCarpetConsent(widget.carpet.id, 'photo');
      final ai = await api.getCarpetConsent(widget.carpet.id, 'ai');
      if (!mounted) return;
      setState(() {
        _photoConsent = photo;
        _aiConsent = ai;
        _agreed = photo.granted && ai.granted;
      });
    } catch (e) {
      if (mounted) setState(() => _error = 'İzin metinleri yüklenemedi.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _takePhoto(ImageSource source) async {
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

    setState(() {
      _bytes = bytes;
      _analysis = null;
      _busy = true;
      _error = null;
    });
    try {
      final carpetId = widget.carpet.id;
      if (!_photoConsent!.granted) {
        await api.grantCarpetConsent(carpetId, 'photo', _photoConsent!.version);
      }
      if (!_aiConsent!.granted) {
        await api.grantCarpetConsent(carpetId, 'ai', _aiConsent!.version);
      }
      final photoId = await api.uploadCarpetPhoto(carpetId, bytes);
      final analysis = await api.analyzePhoto(photoId);
      if (!mounted) return;
      setState(() {
        _photoId = photoId;
        _analysis = analysis;
      });
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _apply() async {
    final analysis = _analysis!;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      int? typeId;
      if (analysis.typeCode != null) {
        final types = await api.getCarpetTypes();
        typeId = types
            .where((type) => type.code == analysis.typeCode)
            .firstOrNull
            ?.id;
      }
      final hasStain = analysis.findings.any((finding) => finding.isStain);
      final updated = await api.applyAnalysisToCarpet(
        _photoId!,
        analysis.id,
        carpetTypeId: typeId,
        texture: analysis.texture,
        hasStains: hasStain ? true : null,
      );
      if (!mounted) return;
      ScaffoldMessenger.of(
        context,
      ).showSnackBar(const SnackBar(content: Text('Halı kartı güncellendi.')));
      Navigator.of(context).pop(updated);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (e) {
      if (mounted) setState(() => _error = 'Sunucuya bağlanılamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final analysis = _analysis;
    final ready = _photoConsent != null && _aiConsent != null;
    return FormPage(
      overline: widget.carpet.name,
      title: 'Fotoğrafla tanıt',
      subtitle:
          'Yapay zekâ halının türünü, dokusunu ve lekelerini tahmin eder.',
      children: [
        const SizedBox(height: 16),
        if (ready && !(_photoConsent!.granted && _aiConsent!.granted))
          SoftBox(
            child: CheckboxListTile(
              contentPadding: EdgeInsets.zero,
              activeColor: AppColors.deep,
              controlAffinity: ListTileControlAffinity.leading,
              title: const Text('İzin veriyorum'),
              subtitle: Padding(
                padding: const EdgeInsets.only(top: 6),
                child: Text(
                  '${_photoConsent!.text}\n\n${_aiConsent!.text}',
                  style: const TextStyle(fontSize: 12),
                ),
              ),
              value: _agreed,
              onChanged: (checked) => setState(() => _agreed = checked == true),
            ),
          ),
        const SizedBox(height: 16),
        if (_bytes != null)
          ClipRRect(
            borderRadius: BorderRadius.circular(16),
            child: Image.memory(_bytes!, height: 220, fit: BoxFit.cover),
          ),
        if (_busy)
          const PageMessage(child: CircularProgressIndicator())
        else if (analysis != null)
          _buildResult(analysis),
        if (_error != null) ...[
          const SizedBox(height: 12),
          Text(_error!, style: const TextStyle(color: AppColors.error)),
        ],
        const SizedBox(height: 16),
        FilledButton.icon(
          onPressed: _busy || !ready || !_agreed
              ? null
              : () => _takePhoto(ImageSource.camera),
          icon: const Icon(Icons.photo_camera_outlined),
          label: Text(_bytes == null ? 'Fotoğraf çek' : 'Yeniden çek'),
        ),
        const SizedBox(height: 8),
        OutlinedButton.icon(
          onPressed: _busy || !ready || !_agreed
              ? null
              : () => _takePhoto(ImageSource.gallery),
          icon: const Icon(Icons.photo_library_outlined),
          label: const Text('Galeriden seç'),
        ),
        const SmallNote(
          'Halının tamamı görünecek şekilde, aydınlık bir yerde çekin.',
        ),
      ],
    );
  }

  Widget _buildResult(AiAnalysis analysis) {
    return Card(
      margin: const EdgeInsets.only(top: 16),
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            const Text('Yapay zekâ tahmini', style: headingStyle),
            const SizedBox(height: 8),
            Text(analysis.summary),
            if (analysis.typeLabel != null) Text('Tür: ${analysis.typeLabel}'),
            if (analysis.texture != null) Text('Doku: ${analysis.texture}'),
            for (final finding in analysis.findings) Text(finding.text),
            const SizedBox(height: 8),
            const Text(
              'Bu bir tahmindir. Bulunamayan alanlar boş kalır; '
              'onları kendiniz doldurabilirsiniz.',
              style: TextStyle(fontSize: 12, color: Colors.black54),
            ),
            if (analysis.hasSuggestion) ...[
              const SizedBox(height: 12),
              FilledButton(
                onPressed: _busy ? null : _apply,
                child: const Text('Halı kartına uygula'),
              ),
            ],
          ],
        ),
      ),
    );
  }
}
