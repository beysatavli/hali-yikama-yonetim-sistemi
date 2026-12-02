import 'package:material_ui/material_ui.dart';

class AppColors {
  // ---------- BASE COLORS ----------
  static const brand = Color.fromARGB(255, 97, 167, 189);
  //static const brand = Color.fromARGB(255, 145, 163, 149);
  static const pageBackground = Color.fromARGB(255, 232, 239, 247);
  //static const pageBackground = Color.fromARGB(255, 234, 226, 222);
  static const surface = Color(0x99FFFFFF); // see-through white
  static const shadow = Color(0x33000000);
  static const error = Colors.red;
  static const deep = Color.fromARGB(
    255,
    31,
    99,
    173,
  ); // darker blue for main buttons

  // ---------- APP BAR ----------
  static const appBar = brand;
  static const appBarText = Colors.white; // title and back arrow

  // ---------- BOTTOM NAVIGATION BAR ----------
  static const navBar = surface;
  static const navIcon = brand;
  static const navSelected = brand; // pill behind the selected tab
  static const navSelectedIcon = Colors.white;

  // ---------- CARDS AND BOXES ----------
  static const cardBackground = surface;
  static const headerPanel = brand; // big colored box on order / carpet detail

  // ---------- TEXT ----------
  static const title = brand; // section headings, "Halı Yıkama"
  static const highlight = brand; // prices and big numbers
  static const link = brand;
  static const divider = brand;

  // ---------- ICONS ----------
  static const icon = Color.fromARGB(255, 128, 207, 191);
  static const iconCircle = brand; // faded circle behind an icon
  static const avatar = brand; // circle with initials
  static const star = brand;

  // ---------- BUTTONS ----------
  static const button = deep;
  static const secondaryButton = surface;
  static const secondaryButtonText = brand;

  // ---------- TEXT FIELDS ----------
  static const fieldBackground = surface;
  static const fieldFocus = brand; // ring around the active field
  static const sectionField = Colors.white; // flat fields in section cards
  static const screenTitle = Color(0xFF1F2A33);

  // ---------- CHIPS, PILLS, DOTS ----------
  static const chipBackground = surface;
  static const slotBackground = Color(0xFFFFFBF6); // unselected time slot
  static const selected = brand; // selected chip, carousel dot
  static const tag = brand; // service pills, firm reply box
}

class SoftShadowBorder extends UnderlineInputBorder {
  final Color lineColor;
  final bool hasShadow;

  const SoftShadowBorder({
    this.lineColor = Colors.transparent,
    this.hasShadow = true,
  }) : super(
         borderSide: BorderSide.none,
         borderRadius: const BorderRadius.all(Radius.circular(24)),
       );

  @override
  SoftShadowBorder copyWith({
    BorderSide? borderSide,
    BorderRadius? borderRadius,
  }) {
    return SoftShadowBorder(lineColor: lineColor, hasShadow: hasShadow);
  }

  @override
  bool operator ==(Object other) =>
      other is SoftShadowBorder &&
      other.lineColor == lineColor &&
      other.hasShadow == hasShadow;

  @override
  int get hashCode => Object.hash(lineColor, hasShadow);

  @override
  ShapeBorder? lerpFrom(ShapeBorder? a, double t) => this;

  @override
  ShapeBorder? lerpTo(ShapeBorder? b, double t) => this;

  @override
  void paint(
    Canvas canvas,
    Rect rect, {
    double? gapStart,
    double gapExtent = 0.0,
    double gapPercentage = 0.0,
    TextDirection? textDirection,
  }) {
    final shape = borderRadius.toRRect(rect);

    if (hasShadow) {
      canvas.drawRRect(
        shape,
        Paint()
          ..color = AppColors.shadow
          ..maskFilter = const MaskFilter.blur(BlurStyle.outer, 10),
      );
    }

    if (lineColor.a > 0) {
      canvas.drawDRRect(shape, shape.deflate(1.5), Paint()..color = lineColor);
    }
  }
}

ThemeData buildTheme() {
  final pill = RoundedRectangleBorder(borderRadius: BorderRadius.circular(20));

  return ThemeData(
    colorScheme: ColorScheme.fromSeed(
      seedColor: AppColors.brand,
      primary: AppColors.brand,
      surface: AppColors.pageBackground,
    ),
    scaffoldBackgroundColor: AppColors.pageBackground,
    appBarTheme: const AppBarTheme(
      backgroundColor: AppColors.appBar,
      foregroundColor: AppColors.appBarText,
      elevation: 0,
      scrolledUnderElevation: 0,
      titleTextStyle: TextStyle(
        color: AppColors.appBarText,
        fontSize: 20,
        fontWeight: FontWeight.bold,
      ),
    ),
    cardTheme: CardThemeData(
      color: AppColors.cardBackground,
      elevation: 8,
      shadowColor: AppColors.shadow,
      margin: const EdgeInsets.symmetric(vertical: 8),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(15)),
    ),
    inputDecorationTheme: const InputDecorationTheme(
      filled: true,
      fillColor: AppColors.fieldBackground,
      prefixIconColor: AppColors.icon,
      border: SoftShadowBorder(),
      enabledBorder: SoftShadowBorder(),
      focusedBorder: SoftShadowBorder(lineColor: AppColors.fieldFocus),
      errorBorder: SoftShadowBorder(lineColor: AppColors.error),
      focusedErrorBorder: SoftShadowBorder(lineColor: AppColors.error),
    ),
    chipTheme: ChipThemeData(
      backgroundColor: AppColors.chipBackground,
      side: BorderSide.none,
      elevation: 4,
      shadowColor: AppColors.shadow,
      shape: pill,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: AppColors.button,
        minimumSize: const Size.fromHeight(52),
        shape: pill,
        elevation: 0,
        shadowColor: AppColors.shadow,
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: AppColors.secondaryButtonText,
        backgroundColor: AppColors.secondaryButton,
        minimumSize: const Size.fromHeight(52),
        shape: pill,
        side: BorderSide.none,
        elevation: 6,
        shadowColor: AppColors.shadow,
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: AppColors.navBar,
      elevation: 8,
      shadowColor: AppColors.shadow,
      indicatorColor: AppColors.navSelected,
      iconTheme: WidgetStateProperty.resolveWith((states) {
        if (states.contains(WidgetState.selected)) {
          return const IconThemeData(color: AppColors.navSelectedIcon);
        }
        return const IconThemeData(color: AppColors.navIcon);
      }),
      labelTextStyle: WidgetStateProperty.resolveWith((states) {
        final selected = states.contains(WidgetState.selected);
        return TextStyle(
          fontSize: 12,
          fontWeight: selected ? FontWeight.bold : FontWeight.normal,
          color: selected ? AppColors.brand : AppColors.navIcon,
        );
      }),
    ),
  );
}

class SheetEdge extends StatelessWidget implements PreferredSizeWidget {
  final double height;

  const SheetEdge({super.key, this.height = 24});

  @override
  Size get preferredSize => Size.fromHeight(height);

  @override
  Widget build(BuildContext context) {
    return Container(
      height: height,
      decoration: BoxDecoration(
        color: Theme.of(context).scaffoldBackgroundColor,
        borderRadius: const BorderRadius.vertical(top: Radius.circular(32)),
      ),
    );
  }
}
