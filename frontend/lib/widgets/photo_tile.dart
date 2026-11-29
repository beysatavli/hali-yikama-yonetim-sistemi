import 'package:material_ui/material_ui.dart';

import '../models/evidence.dart';
import '../services/api_service.dart';

class PhotoTile extends StatelessWidget {
  final CarpetPhoto photo;
  final VoidCallback? onLink;
  final VoidCallback? onAnalyze;

  const PhotoTile({
    super.key,
    required this.photo,
    this.onLink,
    this.onAnalyze,
  });

  Widget _image({BoxFit? fit}) {
    return Image.network(
      '${ApiService.baseUrl}${photo.contentPath}',
      headers: api.photoHeaders,
      fit: fit,
      errorBuilder: (context, error, stackTrace) => const Center(
        child: Icon(Icons.broken_image_outlined, color: Colors.black54),
      ),
    );
  }

  void _open(BuildContext context) {
    showDialog<void>(
      context: context,
      builder: (dialogContext) => Dialog(
        clipBehavior: Clip.antiAlias,
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Flexible(child: InteractiveViewer(child: _image())),
            Padding(
              padding: const EdgeInsets.all(16),
              child: Text([photo.phaseText, ?photo.caption].join('  •  ')),
            ),
            if (onAnalyze != null)
              TextButton.icon(
                onPressed: () {
                  Navigator.pop(dialogContext);
                  onAnalyze!();
                },
                icon: const Icon(Icons.auto_awesome),
                label: const Text('Yapay zekâ ile incele'),
              ),
            if (onLink != null)
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: TextButton.icon(
                  onPressed: () {
                    Navigator.pop(dialogContext);
                    onLink!();
                  },
                  icon: const Icon(Icons.link),
                  label: const Text('Leke veya hasara bağla'),
                ),
              ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return GestureDetector(
      onTap: () => _open(context),
      child: ClipRRect(
        borderRadius: BorderRadius.circular(12),
        child: Stack(
          fit: StackFit.expand,
          children: [
            _image(fit: BoxFit.cover),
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
}

class PhotoGrid extends StatelessWidget {
  final List<CarpetPhoto> photos;
  final VoidCallback? Function(CarpetPhoto photo)? linkAction;
  final VoidCallback? Function(CarpetPhoto photo)? analyzeAction;

  const PhotoGrid({
    super.key,
    required this.photos,
    this.linkAction,
    this.analyzeAction,
  });

  @override
  Widget build(BuildContext context) {
    if (photos.isEmpty) return const Text('Henüz fotoğraf yok.');
    return GridView.count(
      crossAxisCount: 3,
      mainAxisSpacing: 8,
      crossAxisSpacing: 8,
      shrinkWrap: true,
      physics: const NeverScrollableScrollPhysics(),
      children: [
        for (final photo in photos)
          PhotoTile(
            photo: photo,
            onLink: linkAction?.call(photo),
            onAnalyze: analyzeAction?.call(photo),
          ),
      ],
    );
  }
}
