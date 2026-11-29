import 'package:material_ui/material_ui.dart';

import '../models/appointment.dart';
import '../theme.dart';

class SlotPicker extends StatelessWidget {
  final List<TimeSlot> slots;
  final int? selectedId;
  final ValueChanged<int> onSelected;

  const SlotPicker({
    super.key,
    required this.slots,
    required this.selectedId,
    required this.onSelected,
  });

  @override
  Widget build(BuildContext context) {
    if (slots.isEmpty) {
      return const Padding(
        padding: EdgeInsets.symmetric(vertical: 12),
        child: Text('Bu firmanın şu an uygun saati yok.'),
      );
    }

    return Wrap(
      spacing: 8,
      runSpacing: 8,
      children: [
        for (final slot in slots)
          ChoiceChip(
            label: Text('${slot.dayText}  ${slot.hourText}'),
            labelStyle: TextStyle(
              color: slot.id == selectedId ? Colors.white : AppColors.selected,
              fontWeight: FontWeight.w600,
            ),
            selected: slot.id == selectedId,
            selectedColor: AppColors.selected,
            backgroundColor: AppColors.slotBackground,
            showCheckmark: false,
            onSelected: (_) => onSelected(slot.id),
          ),
      ],
    );
  }
}
