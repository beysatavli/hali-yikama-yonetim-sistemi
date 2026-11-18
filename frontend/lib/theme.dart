import 'package:material_ui/material_ui.dart';

class AppColors {
  //static const green = Color.fromARGB(255, 145, 163, 149);
  static const green = Color.fromARGB(255, 157, 112, 112);
  //static const cream = Color.fromARGB(255, 234, 226, 222);
  static const cream = Color.fromARGB(255, 235, 229, 217);
  static const card = Color(0xFFFFFBF6);
  static const sand = Color.fromARGB(255, 205, 181, 156);
  static const border = Color.fromARGB(255, 92, 199, 57);
  static const glass = Color(0x99FFFFFF);
  static const shadow = Color(0x33000000);
}

class SoftShadowBorder extends UnderlineInputBorder {
  final Color lineColor;

  const SoftShadowBorder({this.lineColor = Colors.transparent})
    : super(
        borderSide: BorderSide.none,
        borderRadius: const BorderRadius.all(Radius.circular(24)),
      );

  @override
  SoftShadowBorder copyWith({
    BorderSide? borderSide,
    BorderRadius? borderRadius,
  }) {
    return SoftShadowBorder(lineColor: lineColor);
  }

  @override
  bool operator ==(Object other) =>
      other is SoftShadowBorder && other.lineColor == lineColor;

  @override
  int get hashCode => lineColor.hashCode;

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

    canvas.drawRRect(
      shape,
      Paint()
        ..color = AppColors.shadow
        ..maskFilter = const MaskFilter.blur(BlurStyle.outer, 10),
    );

    if (lineColor.a > 0) {
      canvas.drawDRRect(shape, shape.deflate(1.5), Paint()..color = lineColor);
    }
  }
}

ThemeData buildTheme() {
  final pill = RoundedRectangleBorder(borderRadius: BorderRadius.circular(20));

  return ThemeData(
    colorScheme: ColorScheme.fromSeed(
      seedColor: AppColors.green,
      primary: AppColors.green,
      surface: AppColors.cream,
    ),
    scaffoldBackgroundColor: AppColors.cream,
    appBarTheme: const AppBarTheme(
      backgroundColor: AppColors.green,
      foregroundColor: Colors.white,
      elevation: 0,
      scrolledUnderElevation: 0,
      titleTextStyle: TextStyle(
        color: Colors.white,
        fontSize: 20,
        fontWeight: FontWeight.bold,
      ),
    ),
    cardTheme: CardThemeData(
      color: AppColors.glass,
      elevation: 8,
      shadowColor: AppColors.shadow,
      margin: const EdgeInsets.symmetric(vertical: 8),
      shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
    ),
    inputDecorationTheme: const InputDecorationTheme(
      filled: true,
      fillColor: AppColors.glass,
      prefixIconColor: AppColors.green,
      border: SoftShadowBorder(),
      enabledBorder: SoftShadowBorder(),
      focusedBorder: SoftShadowBorder(lineColor: AppColors.green),
      errorBorder: SoftShadowBorder(lineColor: Colors.red),
      focusedErrorBorder: SoftShadowBorder(lineColor: Colors.red),
    ),
    chipTheme: ChipThemeData(
      backgroundColor: AppColors.glass,
      side: BorderSide.none,
      elevation: 4,
      shadowColor: AppColors.shadow,
      shape: pill,
    ),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: AppColors.green,
        minimumSize: const Size.fromHeight(52),
        shape: pill,
        elevation: 6,
        shadowColor: AppColors.shadow,
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.bold),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: AppColors.green,
        backgroundColor: AppColors.glass,
        minimumSize: const Size.fromHeight(52),
        shape: pill,
        side: BorderSide.none,
        elevation: 6,
        shadowColor: AppColors.shadow,
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: AppColors.glass,
      elevation: 8,
      shadowColor: AppColors.shadow,
      indicatorColor: AppColors.green,
      iconTheme: WidgetStateProperty.resolveWith((states) {
        if (states.contains(WidgetState.selected)) {
          return const IconThemeData(color: Colors.white);
        }
        return const IconThemeData(color: AppColors.green);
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
