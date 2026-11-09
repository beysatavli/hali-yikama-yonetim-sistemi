import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/main.dart';

void main() {
  testWidgets('app opens on the login screen', (WidgetTester tester) async {
    await tester.pumpWidget(const HaliApp());

    expect(find.text('Giris Yap'), findsOneWidget);
    expect(find.text('Telefon Numarasi'), findsOneWidget);
  });
}
