class ReorderDraft {
  final int vendorId;
  final Map<int, List<int>> extrasByCarpet;
  final bool hasSkipped;

  ReorderDraft({
    required this.vendorId,
    required this.extrasByCarpet,
    required this.hasSkipped,
  });

  factory ReorderDraft.fromJson(Map<String, dynamic> json) {
    final items = json['items'] as List;
    return ReorderDraft(
      vendorId: json['vendor_id'] as int,
      extrasByCarpet: {
        for (final item in items)
          item['carpet_id'] as int: [
            for (final id in item['extra_service_ids'] as List) id as int,
          ],
      },
      hasSkipped:
          (json['archived_carpet_ids'] as List).isNotEmpty ||
          items.any(
            (item) =>
                (item['unavailable_extra_service_ids'] as List).isNotEmpty,
          ),
    );
  }
}
