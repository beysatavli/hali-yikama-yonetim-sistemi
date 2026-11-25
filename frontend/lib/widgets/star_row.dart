import 'package:material_ui/material_ui.dart';

import '../theme.dart';

class StarRow extends StatelessWidget {
  final int rating;
  final double size;
  final ValueChanged<int>? onChanged;

  const StarRow({
    super.key,
    required this.rating,
    this.size = 18,
    this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Row(
      mainAxisSize: MainAxisSize.min,
      children: [
        for (var star = 1; star <= 5; star++)
          GestureDetector(
            onTap: onChanged == null ? null : () => onChanged!(star),
            child: Icon(
              star <= rating ? Icons.star : Icons.star_outline,
              size: size,
              color: AppColors.green,
            ),
          ),
      ],
    );
  }
}
