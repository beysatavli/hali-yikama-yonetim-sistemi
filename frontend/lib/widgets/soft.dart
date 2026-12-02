import 'package:material_ui/material_ui.dart';

import '../theme.dart';

const serifStyle = TextStyle(color: AppColors.screenTitle);

// heading style for card and section titles
const headingStyle = TextStyle(fontSize: 19, color: AppColors.screenTitle);

// top bar without color, with a round white back button
class PlainAppBar extends StatelessWidget implements PreferredSizeWidget {
  final Widget? action; // optional button on the right

  const PlainAppBar({super.key, this.action});

  @override
  Size get preferredSize => const Size.fromHeight(kToolbarHeight);

  @override
  Widget build(BuildContext context) {
    return AppBar(
      backgroundColor: AppColors.pageBackground,
      automaticallyImplyLeading: false,
      leadingWidth: 68,
      actions: [
        if (action != null)
          Padding(padding: const EdgeInsets.only(right: 16), child: action),
      ],
      leading: Navigator.of(context).canPop()
          ? Padding(
              padding: const EdgeInsets.only(left: 20),
              child: Center(
                child: IconButton(
                  onPressed: () => Navigator.of(context).pop(),
                  tooltip: 'Geri',
                  style: IconButton.styleFrom(
                    backgroundColor: Colors.white,
                    foregroundColor: AppColors.deep,
                  ),
                  icon: const Icon(Icons.arrow_back),
                ),
              ),
            )
          : null,
    );
  }
}

// big title with a short stripe under it
class ScreenTitle extends StatelessWidget {
  final String text;

  const ScreenTitle(this.text, {super.key});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(text, style: serifStyle.copyWith(fontSize: 32)),
        const SizedBox(height: 8),
        Container(
          width: 40,
          height: 5,
          decoration: BoxDecoration(
            color: AppColors.brand,
            borderRadius: BorderRadius.circular(3),
          ),
        ),
      ],
    );
  }
}

// everything inside (fields, cards, chips, buttons) is flat and white
class FlatFields extends StatelessWidget {
  final Widget child;

  const FlatFields({super.key, required this.child});

  OutlineInputBorder _border([Color? color]) {
    return OutlineInputBorder(
      borderRadius: BorderRadius.circular(18),
      borderSide: color == null
          ? BorderSide.none
          : BorderSide(color: color, width: 1.5),
    );
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);

    return Theme(
      data: theme.copyWith(
        cardTheme: theme.cardTheme.copyWith(
          color: Colors.white,
          elevation: 0,
          margin: const EdgeInsets.symmetric(vertical: 6),
        ),
        chipTheme: theme.chipTheme.copyWith(
          backgroundColor: Colors.white,
          elevation: 0,
          pressElevation: 0,
          side: BorderSide.none,
        ),
        outlinedButtonTheme: OutlinedButtonThemeData(
          style: theme.outlinedButtonTheme.style?.copyWith(
            backgroundColor: const WidgetStatePropertyAll(Colors.white),
            foregroundColor: const WidgetStatePropertyAll(AppColors.deep),
            elevation: const WidgetStatePropertyAll(0),
          ),
        ),
        textButtonTheme: TextButtonThemeData(
          style: TextButton.styleFrom(foregroundColor: AppColors.deep),
        ),
        inputDecorationTheme: theme.inputDecorationTheme.copyWith(
          fillColor: AppColors.sectionField,
          contentPadding: const EdgeInsets.symmetric(
            horizontal: 18,
            vertical: 16,
          ),
          border: _border(),
          enabledBorder: _border(),
          focusedBorder: _border(AppColors.deep),
          errorBorder: _border(AppColors.error),
          focusedErrorBorder: _border(AppColors.error),
        ),
      ),
      child: child,
    );
  }
}

// small label above a field
class LabeledField extends StatelessWidget {
  final String label;
  final Widget child;

  const LabeledField({super.key, required this.label, required this.child});

  @override
  Widget build(BuildContext context) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(6, 16, 6, 6),
          child: Text(
            label,
            style: const TextStyle(fontSize: 13, color: Colors.black54),
          ),
        ),
        child,
      ],
    );
  }
}

// heading above a group of fields
class SectionHeading extends StatelessWidget {
  final String text;

  const SectionHeading(this.text, {super.key});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.fromLTRB(6, 28, 6, 0),
      child: Text(text, style: serifStyle.copyWith(fontSize: 20)),
    );
  }
}

// flat white box for rows and switches
class SoftBox extends StatelessWidget {
  final Widget child;

  const SoftBox({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    return Material(
      color: Colors.white,
      borderRadius: BorderRadius.circular(15),
      clipBehavior: Clip.antiAlias,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        child: child,
      ),
    );
  }
}

// colored bar with the title and the curved edge, for the bottom bar tabs
class CurvedTitleBar extends StatelessWidget implements PreferredSizeWidget {
  final String title;
  final Widget? action;

  const CurvedTitleBar({super.key, required this.title, this.action});

  @override
  Size get preferredSize => const Size.fromHeight(72 + 24); // bar + curve

  @override
  Widget build(BuildContext context) {
    return AppBar(
      toolbarHeight: 72,
      automaticallyImplyLeading: false,
      centerTitle: false,
      titleSpacing: 20,
      title: Text(
        title,
        style: serifStyle.copyWith(
          fontSize: 32,
          fontWeight: FontWeight.normal, // the app bar theme would make it bold
          color: AppColors.appBarText,
        ),
      ),
      actions: [
        if (action != null)
          Padding(padding: const EdgeInsets.only(right: 20), child: action),
      ],
      bottom: const SheetEdge(),
    );
  }
}

// a whole page: back button, title, then the content
// (used by form, detail and list screens)
class FormPage extends StatelessWidget {
  final String title;
  final String? subtitle;
  final String? overline; // small text above the title
  final Future<void> Function()? onRefresh; // pull down to reload
  final bool topBar; // false on the bottom bar tabs, which have no back button
  final Widget? action; // button in the top right corner
  final Widget? bottomButton; // stays at the bottom while scrolling
  final List<Widget> children;

  const FormPage({
    super.key,
    required this.title,
    this.subtitle,
    this.overline,
    this.onRefresh,
    this.topBar = true,
    this.action,
    this.bottomButton,
    required this.children,
  });

  @override
  Widget build(BuildContext context) {
    final page = SingleChildScrollView(
      physics: onRefresh == null ? null : const AlwaysScrollableScrollPhysics(),
      padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
      keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
      child: FlatFields(
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            if (overline != null)
              Text(overline!, style: const TextStyle(color: Colors.black54)),
            if (topBar) ScreenTitle(title),
            if (subtitle != null)
              Padding(
                padding: const EdgeInsets.only(top: 12),
                child: Text(
                  subtitle!,
                  style: const TextStyle(color: Colors.black54),
                ),
              ),
            const SizedBox(height: 8),
            ...children,
          ],
        ),
      ),
    );

    final body = onRefresh == null
        ? page
        : RefreshIndicator(onRefresh: onRefresh!, child: page);

    return Scaffold(
      appBar: topBar
          ? PlainAppBar(action: action)
          : CurvedTitleBar(title: title, action: action),
      body: body,
      bottomNavigationBar: bottomButton == null
          ? null
          : SafeArea(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(20, 8, 20, 12),
                child: bottomButton,
              ),
            ),
    );
  }
}

// flat pills where one option can be picked (tap again to clear)
class SoftChoices extends StatelessWidget {
  final Map<String, String> options;
  final String? selected;
  final ValueChanged<String?> onChanged;

  const SoftChoices({
    super.key,
    required this.options,
    required this.selected,
    required this.onChanged,
  });

  @override
  Widget build(BuildContext context) {
    return Wrap(
      spacing: 8,
      children: [
        for (final entry in options.entries)
          ChoiceChip(
            label: Text(entry.value),
            selected: selected == entry.key,
            labelStyle: TextStyle(
              color: selected == entry.key ? Colors.white : AppColors.deep,
            ),
            backgroundColor: Colors.white,
            selectedColor: AppColors.deep,
            elevation: 0,
            pressElevation: 0,
            showCheckmark: false,
            onSelected: (on) => onChanged(on ? entry.key : null),
          ),
      ],
    );
  }
}

// gray note under a button
class SmallNote extends StatelessWidget {
  final String text;

  const SmallNote(this.text, {super.key});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(top: 12),
      child: Text(
        text,
        textAlign: TextAlign.center,
        style: const TextStyle(fontSize: 12, color: Colors.black54),
      ),
    );
  }
}

// round white icon button, for the top right corner
class SoftIconButton extends StatelessWidget {
  final IconData icon;
  final String tooltip;
  final VoidCallback onPressed;

  const SoftIconButton({
    super.key,
    required this.icon,
    required this.tooltip,
    required this.onPressed,
  });

  @override
  Widget build(BuildContext context) {
    return IconButton(
      onPressed: onPressed,
      tooltip: tooltip,
      style: IconButton.styleFrom(
        backgroundColor: Colors.white,
        foregroundColor: AppColors.deep,
      ),
      icon: Icon(icon),
    );
  }
}

// loading, error and empty messages in the middle of a page
class PageMessage extends StatelessWidget {
  final Widget child;

  const PageMessage({super.key, required this.child});

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 48),
      child: Center(child: child),
    );
  }
}

// section heading with a number in a round badge: (1) Halı Bilgileri
class NumberedHeading extends StatelessWidget {
  final int number;
  final String text;

  const NumberedHeading(this.number, this.text, {super.key});

  @override
  Widget build(BuildContext context) {
    return Row(
      children: [
        CircleAvatar(
          radius: 13,
          backgroundColor: AppColors.deep,
          child: Text(
            '$number',
            style: const TextStyle(
              fontSize: 13,
              fontWeight: FontWeight.bold,
              color: Colors.white,
            ),
          ),
        ),
        const SizedBox(width: 10),
        Text(text, style: headingStyle.copyWith(fontWeight: FontWeight.bold)),
      ],
    );
  }
}

// tappable box with a dashed outline, for "add a photo"
class DashedBox extends StatelessWidget {
  final Widget child;
  final VoidCallback? onTap;

  const DashedBox({super.key, required this.child, this.onTap});

  @override
  Widget build(BuildContext context) {
    return InkWell(
      onTap: onTap,
      borderRadius: BorderRadius.circular(20),
      child: CustomPaint(
        painter: _DashedPainter(AppColors.deep.withValues(alpha: 0.5)),
        child: Container(
          width: double.infinity,
          padding: const EdgeInsets.symmetric(vertical: 24, horizontal: 16),
          decoration: BoxDecoration(
            color: AppColors.deep.withValues(alpha: 0.06),
            borderRadius: BorderRadius.circular(20),
          ),
          child: child,
        ),
      ),
    );
  }
}

class _DashedPainter extends CustomPainter {
  final Color color;

  _DashedPainter(this.color);

  @override
  void paint(Canvas canvas, Size size) {
    final paint = Paint()
      ..color = color
      ..style = PaintingStyle.stroke
      ..strokeWidth = 1.5;
    final outline = Path()
      ..addRRect(
        RRect.fromRectAndRadius(Offset.zero & size, const Radius.circular(20)),
      );
    for (final line in outline.computeMetrics()) {
      var distance = 0.0;
      while (distance < line.length) {
        canvas.drawPath(line.extractPath(distance, distance + 6), paint);
        distance += 10; // 6 drawn, 4 empty
      }
    }
  }

  @override
  bool shouldRepaint(_DashedPainter old) => old.color != color;
}
