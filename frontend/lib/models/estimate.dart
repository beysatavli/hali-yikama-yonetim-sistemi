class EstimateLine {
  final String description;
  final double lineTotal;
  final int? itemIndex;

  EstimateLine({
    required this.description,
    required this.lineTotal,
    required this.itemIndex,
  });

  factory EstimateLine.fromJson(Map<String, dynamic> json) {
    return EstimateLine(
      description: json['description'] as String,
      lineTotal: double.parse(
        json['line_total'] as String,
      ), //sends money as text, not numbers
      itemIndex: json['item_index'] as int?,
    );
  }
}

class PriceEstimate {
  final double total;
  final double returnFee;
  final List<EstimateLine> lines;
  final List<String> warnings;
  final String token;

  PriceEstimate({
    required this.total,
    required this.returnFee,
    required this.lines,
    required this.warnings,
    required this.token,
  });

  factory PriceEstimate.fromJson(Map<String, dynamic> json) {
    return PriceEstimate(
      total: double.parse(json['total_amount'] as String),
      returnFee: double.parse(json['conditional_return_fee'] as String),
      lines: (json['items'] as List)
          .map((line) => EstimateLine.fromJson(line))
          .toList(),
      warnings: (json['warnings'] as List)
          .map((warning) => warning['message'] as String)
          .toList(),
      token: json['preview_token'] as String,
    );
  }
}
