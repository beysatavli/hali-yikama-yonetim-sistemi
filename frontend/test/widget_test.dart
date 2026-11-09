import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/main.dart';
import 'package:frontend/models/vendor.dart';

void main() {
  testWidgets('app opens on the login screen', (WidgetTester tester) async {
    await tester.pumpWidget(const HaliApp());

    expect(find.text('Giris Yap'), findsOneWidget);
    expect(find.text('Telefon Numarasi'), findsOneWidget);
  });

  test('Vendor.fromJson reads the backend fields', () {
    final vendor = Vendor.fromJson({
      'id': 1,
      'company_name': 'Kadikoy Temiz Hali',
      'description': null,
      'phone_number': '02161112233',
      'minimum_order_amount': 300,
      'estimated_service_days': 3,
    });

    expect(vendor.companyName, 'Kadikoy Temiz Hali');
    expect(vendor.minimumOrderAmount, 300.0); //num.toDouble()
    expect(vendor.description, null);
  });
}
