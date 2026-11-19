import 'package:file_selector/file_selector.dart';
import 'package:material_ui/material_ui.dart';

import '../models/evidence_photo.dart';
import '../models/evidence_observation.dart';
import '../models/stain.dart';
import '../services/api_service.dart';
import 'evidence_damage_form.dart';
import 'stain_form_screen.dart';

class EvidencePhotosScreen extends StatefulWidget {
  final int id;
  final bool quote;
  final bool canEdit;

  const EvidencePhotosScreen({
    super.key,
    required this.id,
    this.quote = false,
    this.canEdit = false,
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
  late Future<List<EvidenceBundle>> _bundles = _load();
  bool _busy = false;
  String? _error;

  Future<List<EvidenceBundle>> _load() =>
      api.getEvidence(id: widget.id, quote: widget.quote);

  Future<void> _mutate(Future<void> Function() work) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await work();
      if (mounted) setState(() => _bundles = _load());
    } on ApiException catch (error) {
      if (mounted) setState(() => _error = error.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Kanıt işlemi tamamlanamadı.');
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _upload() => _mutate(() async {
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
  });

  Future<void> _addStain() => _mutate(() async {
    final catalog = await api.getEvidenceStainTypes();
    if (!mounted) return;
    if (catalog.isEmpty) throw ApiException('Etkin leke türü bulunamadı.');
    final stain = await Navigator.of(context).push<StainDraft>(
      MaterialPageRoute(
        builder: (_) =>
            StainFormScreen(carpetName: 'Sipariş halısı', catalog: catalog),
      ),
    );
    if (stain != null && mounted) await api.addEvidenceStain(widget.id, stain);
  });

  Future<void> _addDamage() => _mutate(() async {
    final damage = await Navigator.of(context).push<Map<String, dynamic>>(
      MaterialPageRoute(builder: (_) => const EvidenceDamageForm()),
    );
    if (damage != null && mounted) {
      await api.addEvidenceDamage(widget.id, damage);
    }
  });

  Future<void> _link(
    EvidencePhoto photo,
    List<EvidenceObservation> choices,
  ) async {
    final entry = await showDialog<EvidenceObservation>(
      context: context,
      builder: (context) => SimpleDialog(
        title: const Text('Fotoğrafa bağlanacak kayıt'),
        children: [
          for (final candidate in choices)
            SimpleDialogOption(
              onPressed: () => Navigator.of(context).pop(candidate),
              child: Text(candidate.label),
            ),
        ],
      ),
    );
    if (entry == null || !mounted) return;
    await _mutate(() => api.linkEvidencePhoto(photo.id, entry));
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

  List<Widget> _bundle(EvidenceBundle bundle) {
    final unlinked = bundle.observations.where(
      (entry) => !bundle.isLinked(entry),
    );
    return [
      if (widget.quote)
        ListTile(
          title: Text(
            'Halı #${bundle.itemId} · Kontrol #${bundle.inspectionId}',
          ),
        ),
      if (unlinked.isNotEmpty)
        const ListTile(title: Text('Fotoğraf bağlantısı olmayan kayıtlar')),
      for (final entry in unlinked) ListTile(title: Text(entry.label)),
      if (bundle.photos.isEmpty)
        const ListTile(title: Text('Bu kayıt için fotoğraf yok.')),
      for (final photo in bundle.photos) ..._photoTiles(bundle, photo),
    ];
  }

  List<Widget> _photoTiles(EvidenceBundle bundle, EvidencePhoto photo) {
    final linked = bundle.observations.where(
      (entry) => bundle.isLinked(entry, photoId: photo.id),
    );
    final choices =
        widget.canEdit &&
            photo.phase == 'customer' &&
            photo.inspectionId == null
        ? bundle.observations
              .where(
                (entry) =>
                    entry.source == 'customer' &&
                    entry.inspectionId == null &&
                    !bundle.isLinked(entry, photoId: photo.id),
              )
              .toList()
        : <EvidenceObservation>[];
    return [
      ListTile(
        leading: const Icon(Icons.image_outlined),
        title: Text(photo.label),
        subtitle: Text(
          '${photo.source}${photo.inspectionId == null ? '' : ' · Kontrol #${photo.inspectionId}'}',
        ),
        trailing: const Icon(Icons.chevron_right),
        onTap: () => _view(photo),
      ),
      for (final entry in linked)
        Padding(
          padding: const EdgeInsets.only(left: 52, bottom: 6),
          child: Text(entry.label),
        ),
      if (choices.isNotEmpty)
        Align(
          alignment: Alignment.centerLeft,
          child: TextButton(
            onPressed: _busy ? null : () => _link(photo, choices),
            child: const Text('Fotoğrafa kayıt bağla'),
          ),
        ),
    ];
  }

  @override
  Widget build(BuildContext context) => Scaffold(
    appBar: AppBar(
      title: Text(
        widget.quote ? 'Kesin teklif fotoğrafları' : 'Halı fotoğrafları',
      ),
    ),
    body: FutureBuilder(
      future: _bundles,
      builder: (context, snapshot) => ListView(
        padding: const EdgeInsets.all(16),
        children: [
          if (widget.canEdit)
            Wrap(
              spacing: 8,
              children: [
                FilledButton.icon(
                  onPressed: _busy ? null : _upload,
                  icon: const Icon(Icons.add_a_photo_outlined),
                  label: const Text('Fotoğraf ekle'),
                ),
                OutlinedButton(
                  onPressed: _busy ? null : _addStain,
                  child: const Text('Leke bildir'),
                ),
                OutlinedButton(
                  onPressed: _busy ? null : _addDamage,
                  child: const Text('Hasar bildir'),
                ),
              ],
            ),
          if (_busy) const LinearProgressIndicator(),
          if (_error != null) Text(_error!),
          if (snapshot.hasError)
            TextButton(
              onPressed: () => setState(() => _bundles = _load()),
              child: const Text('Kanıtlar yüklenemedi. Tekrar dene'),
            )
          else if (!snapshot.hasData)
            const LinearProgressIndicator()
          else
            for (final bundle in snapshot.data!) ..._bundle(bundle),
        ],
      ),
    ),
  );
}
