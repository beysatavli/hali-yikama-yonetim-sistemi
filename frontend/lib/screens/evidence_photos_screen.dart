import 'package:file_selector/file_selector.dart';
import 'package:material_ui/material_ui.dart';

import '../models/evidence_photo.dart';
import '../services/api_service.dart';

class EvidencePhotosScreen extends StatefulWidget {
  final int id;
  final bool quote;
  final bool canUpload;

  const EvidencePhotosScreen({
    super.key,
    required this.id,
    this.quote = false,
    this.canUpload = false,
  });

  @override
  State<EvidencePhotosScreen> createState() => _EvidencePhotosScreenState();
}

class _EvidencePhotosScreenState extends State<EvidencePhotosScreen> {
  static const images = XTypeGroup(
    label: 'JPEG, PNG veya WebP',
    extensions: ['jpg', 'jpeg', 'png', 'webp'],
    mimeTypes: ['image/jpeg', 'image/png', 'image/webp'],
    uniformTypeIdentifiers: [
      'public.jpeg',
      'public.png',
      'org.webmproject.webp',
    ],
  );
  late Future<List<EvidencePhoto>> _photos = _load();
  bool _uploading = false;
  String? _error;

  Future<List<EvidencePhoto>> _load() =>
      api.getEvidencePhotos(id: widget.id, quote: widget.quote);

  Future<void> _upload() async {
    setState(() {
      _uploading = true;
      _error = null;
    });
    try {
      final file = await openFile(acceptedTypeGroups: [images]);
      if (file == null || !mounted) return;
      final extension = file.name.split('.').last.toLowerCase();
      final contentType = switch (extension) {
        'jpg' || 'jpeg' => 'image/jpeg',
        'png' => 'image/png',
        'webp' => 'image/webp',
        _ => file.mimeType ?? '',
      };
      final length = await file.length();
      if (length <= 0 ||
          length > ApiService.maxPhotoBytes ||
          !ApiService.photoTypes.contains(contentType)) {
        throw ApiException(
          'En fazla 10 MiB boyutunda JPEG, PNG veya WebP seçin.',
        );
      }
      final bytes = await file.readAsBytes();
      if (!mounted) return;
      await api.uploadCustomerPhoto(widget.id, bytes, file.name, contentType);
      if (mounted) setState(() => _photos = _load());
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Fotoğraf yüklenemedi.');
    } finally {
      if (mounted) setState(() => _uploading = false);
    }
  }

  Future<void> _view(EvidencePhoto photo) async {
    final image = api.getEvidencePhoto(photo.id).then(MemoryImage.new);
    try {
      await showDialog<void>(
        context: context,
        builder: (context) => AlertDialog(
          title: Text(photo.label),
          content: FutureBuilder(
            future: image,
            builder: (context, snapshot) {
              if (snapshot.hasError) return const Text('Fotoğraf açılamadı.');
              if (!snapshot.hasData) return const LinearProgressIndicator();
              return Image(image: snapshot.data!, fit: BoxFit.contain);
            },
          ),
          actions: [
            TextButton(
              onPressed: () => Navigator.of(context).pop(),
              child: const Text('Kapat'),
            ),
          ],
        ),
      );
    } finally {
      try {
        await (await image).evict();
      } catch (_) {
        // The dialog already shows the download error.
      }
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(
        widget.quote ? 'Kesin teklif fotoğrafları' : 'Halı fotoğrafları',
      ),
    ),
    body: FutureBuilder(
      future: _photos,
      builder: (context, snapshot) => ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (widget.canUpload)
            FilledButton.icon(
              onPressed: _uploading ? null : _upload,
              icon: const Icon(Icons.add_a_photo_outlined),
              label: Text(_uploading ? 'Yükleniyor…' : 'Fotoğraf ekle'),
            ),
          if (_error != null) Text(_error!),
          if (snapshot.hasError)
            TextButton(
              onPressed: () => setState(() => _photos = _load()),
              child: const Text('Fotoğraflar yüklenemedi. Tekrar dene'),
            )
          else if (!snapshot.hasData)
            const LinearProgressIndicator()
          else if (snapshot.data!.isEmpty)
            const ListTile(title: Text('Bu kayıt için fotoğraf yok.'))
          else
            for (final photo in snapshot.data!)
              ListTile(
                leading: const Icon(Icons.image_outlined),
                title: Text(photo.label),
                subtitle: Text(
                  '${photo.source}${photo.inspectionId == null ? '' : ' · Kontrol #${photo.inspectionId}'}',
                ),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => _view(photo),
              ),
        ],
      ),
    ),
  );
}
