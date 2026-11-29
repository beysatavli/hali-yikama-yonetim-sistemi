import 'package:material_ui/material_ui.dart';

import '../theme.dart';

const serifStyle = TextStyle(
  fontFamily: 'Georgia',
  fontFamilyFallback: ['serif'], // Android has no Georgia
  color: AppColors.screenTitle,
);

// top bar without color, with a round white back button
class PlainAppBar extends StatelessWidget implements PreferredSizeWidget {
  const PlainAppBar({super.key});

  @override
  Size get preferredSize => const Size.fromHeight(kToolbarHeight);

  @override
  Widget build(BuildContext context) {
    return AppBar(
      backgroundColor: AppColors.pageBackground,
      automaticallyImplyLeading: false,
      leadingWidth: 68,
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

// big serif title with a short stripe under it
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

// every field inside this widget is white, soft cornered and shadowless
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

// serif heading above a group of fields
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
      borderRadius: BorderRadius.circular(20),
      clipBehavior: Clip.antiAlias,
      child: Padding(
        padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 4),
        child: child,
      ),
    );
  }
}

// the whole page of a form: back button, title, then the fields
class FormPage extends StatelessWidget {
  final String title;
  final String? subtitle;
  final List<Widget> children;

  const FormPage({
    super.key,
    required this.title,
    this.subtitle,
    required this.children,
  });

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: const PlainAppBar(),
      body: SingleChildScrollView(
        padding: const EdgeInsets.fromLTRB(20, 8, 20, 32),
        keyboardDismissBehavior: ScrollViewKeyboardDismissBehavior.onDrag,
        child: FlatFields(
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.stretch,
            children: [
              ScreenTitle(title),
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
