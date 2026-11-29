class AiFinding {
  final bool isStain;
  final String label;
  final double confidence;

  AiFinding({
    required this.isStain,
    required this.label,
    required this.confidence,
  });

  String get text =>
      '${isStain ? 'Leke' : 'Hasar'}: $label  •  %${(confidence * 100).round()}';
}

class AiAnalysis {
  final bool succeeded;
  final bool imageUsable;
  final List<AiFinding> findings;
  final String? error;

  AiAnalysis({
    required this.succeeded,
    required this.imageUsable,
    required this.findings,
    required this.error,
  });

  factory AiAnalysis.fromJson(Map<String, dynamic> json) {
    final result = json['raw_result'] as Map<String, dynamic>;
    return AiAnalysis(
      succeeded: json['status'] == 'succeeded',
      imageUsable: result['image_usable'] as bool? ?? false,
      findings: [
        for (final finding in result['findings'] as List? ?? [])
          AiFinding(
            isStain: finding['kind'] == 'stain',
            label: finding['label'] as String,
            confidence: (finding['confidence'] as num).toDouble(),
          ),
      ],
      error: json['error_message'] as String?,
    );
  }

  String get summary {
    if (!succeeded) return error ?? 'Analiz tamamlanamadı.';
    if (!imageUsable) return 'Fotoğraf incelenemedi, daha net çekin.';
    if (findings.isEmpty) return 'Görünür leke veya hasar bulunamadı.';
    return '${findings.length} bulgu';
  }
}

class StatusChange {
  final String status;
  final DateTime changedAt;

  StatusChange({required this.status, required this.changedAt});

  factory StatusChange.fromJson(Map<String, dynamic> json) {
    return StatusChange(
      status: json['new_status'] as String,
      changedAt: DateTime.parse(json['changed_at'] as String).toLocal(),
    );
  }

  String get dateText {
    String two(int n) => n.toString().padLeft(2, '0');
    return '${two(changedAt.day)}.${two(changedAt.month)} ${two(changedAt.hour)}:${two(changedAt.minute)}';
  }
}
