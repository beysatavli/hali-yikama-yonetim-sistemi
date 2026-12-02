import 'package:material_ui/material_ui.dart';

import '../theme.dart';

// the order's stages as a chain: finished stages are colored
class OrderChain extends StatelessWidget {
  final String status;

  const OrderChain({super.key, required this.status});

  static const _stages = [
    'Sipariş\nalındı',
    'Teslim\nalındı',
    'Kontrol ve\nfiyat',
    'Yıkama',
    'Teslimat',
  ];

  // which stage each order status belongs to
  static const _stageOf = {
    'pending': 0,
    'pickup_scheduled': 1,
    'picked_up': 1,
    'at_facility': 2,
    'under_inspection': 2,
    'awaiting_price_approval': 2,
    'awaiting_payment': 2,
    'paid': 3,
    'washing': 3,
    'stain_treatment': 3,
    'washed': 3,
    'drying': 3,
    'quality_control': 3,
    'rework': 3,
    'packaged': 3,
    'ready_for_delivery': 4,
    'out_for_delivery': 4,
  };

  // cancelled, rejected and returned orders don't follow the chain
  static bool appliesTo(String status) =>
      status == 'delivered' || _stageOf.containsKey(status);

  @override
  Widget build(BuildContext context) {
    // delivered means every stage is finished
    final current = status == 'delivered'
        ? _stages.length
        : (_stageOf[status] ?? 0);
    final last = _stages.length - 1;

    Widget line(bool colored, bool visible) => Expanded(
      child: Container(
        height: 3,
        color: !visible
            ? Colors.transparent
            : colored
            ? AppColors.deep
            : AppColors.pageBackground,
      ),
    );

    return Card(
      child: Padding(
        padding: const EdgeInsets.fromLTRB(8, 18, 8, 14),
        child: Row(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            for (var i = 0; i < _stages.length; i++)
              Expanded(
                child: Column(
                  children: [
                    Row(
                      children: [
                        line(i <= current, i > 0),
                        _buildDot(done: i < current, now: i == current),
                        line(i < current, i < last),
                      ],
                    ),
                    const SizedBox(height: 8),
                    Text(
                      _stages[i],
                      textAlign: TextAlign.center,
                      style: TextStyle(
                        fontSize: 11,
                        fontWeight: i == current
                            ? FontWeight.bold
                            : FontWeight.normal,
                        color: i <= current ? Colors.black87 : Colors.black45,
                      ),
                    ),
                  ],
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildDot({required bool done, required bool now}) {
    if (done) {
      return const CircleAvatar(
        radius: 13,
        backgroundColor: AppColors.deep,
        child: Icon(Icons.check, size: 16, color: Colors.white),
      );
    }
    if (now) {
      return CircleAvatar(
        radius: 14,
        backgroundColor: AppColors.deep.withValues(alpha: 0.25),
        child: const CircleAvatar(radius: 8, backgroundColor: AppColors.deep),
      );
    }
    return CircleAvatar(
      radius: 13,
      backgroundColor: AppColors.pageBackground,
      child: const CircleAvatar(radius: 5, backgroundColor: Colors.white),
    );
  }
}
