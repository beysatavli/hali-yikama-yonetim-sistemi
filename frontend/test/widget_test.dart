import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/main.dart';
import 'package:frontend/models/user.dart';

void main() {
  testWidgets('home screen shows the app name', (WidgetTester tester) async {
    await tester.pumpWidget(const HaliApp());

    expect(find.text('Hali Yikama'), findsOneWidget);
  });

  test('AppUser.fromJson reads the backend fields', () {
    final user = AppUser.fromJson({
      'id': 7,
      'full_name': 'Selma',
      'phone_number': '555',
      'email': null,
      'roles': ['customer'],
    });

    expect(user.id, 7);
    expect(user.fullName, 'Selma');
    expect(user.phoneNumber, '555');
    expect(user.email, isNull);
    expect(user.isCustomer, true);
  });
}
