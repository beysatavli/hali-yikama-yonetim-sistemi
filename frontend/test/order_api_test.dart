import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/models/order.dart';
import 'package:frontend/services/api_service.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test(
    'order submission sends authenticated carpet and address snapshots',
    () async {
      final address = {
        'recipient_name': 'Demo Müşteri',
        'city_name': 'İstanbul',
      };
      final service = ApiService(
        client: MockClient((request) async {
          expect(request.method, 'POST');
          expect(request.url.path, '/api/orders/');
          expect(request.headers['Authorization'], 'Bearer demo-token');
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          expect(body['vendor_id'], 12);
          expect(body['items'], [
            {'carpet_id': 7},
            {'carpet_id': 8},
          ]);
          expect(body['pickup_address'], address);
          expect(body['delivery_address'], address);
          return http.Response(
            jsonEncode({
              'id': 15,
              'vendor_id': 12,
              'status': 'pending',
              'items': [
                {'declared_name': 'Yün halı'},
              ],
            }),
            201,
            headers: {'content-type': 'application/json; charset=utf-8'},
          );
        }),
      )..token = 'demo-token';
      final order = await service.createOrder(
        vendorId: 12,
        carpetIds: [7, 8],
        address: address,
      );
      expect(order.id, 15);
      expect(order.carpets, ['Yün halı']);
      expect(orderStatusLabel(order.status), 'Talebiniz alındı');
    },
  );

  test('full slot returns a recoverable appointment error', () async {
    final service = ApiService(
      client: MockClient((request) async {
        expect(request.url.path, '/api/appointments/');
        expect(jsonDecode(request.body), {
          'order_id': 15,
          'appointment_type': 'pickup',
          'time_slot_id': 4,
        });
        return http.Response(
          jsonEncode({'detail': 'Saat aralığı doldu.'}),
          409,
          headers: {'content-type': 'application/json; charset=utf-8'},
        );
      }),
    );
    await expectLater(
      service.bookPickup(15, 4),
      throwsA(
        isA<ApiException>().having(
          (error) => error.message,
          'message',
          'Saat aralığı doldu.',
        ),
      ),
    );
  });

  test(
    'network and invalid server responses produce user-facing errors',
    () async {
      for (final client in [
        MockClient((_) async => throw http.ClientException('offline')),
        MockClient((_) async => http.Response('<html>error</html>', 502)),
      ]) {
        final service = ApiService(client: client);
        await expectLater(service.getOrder(15), throwsA(isA<ApiException>()));
      }
    },
  );

  test(
    'slot timestamps keep timezone and terminal appointments permit retry',
    () {
      final slot = PickupSlot.fromJson({
        'id': 4,
        'starts_at': '2026-11-15T10:00:00+03:00',
        'ends_at': '2026-11-15T12:00:00+03:00',
      });
      expect(slot.endsAt.difference(slot.startsAt), const Duration(hours: 2));
      expect(slot.startsAt.toUtc().hour, 7);
      for (final status in [
        'requested',
        'confirmed',
        'completed',
        'cancelled',
        'rejected',
      ]) {
        final appointment = CustomerAppointment.fromJson({
          'id': 1,
          'status': status,
          'proposal_source': 'customer',
        });
        expect(appointment.isOpen, !['cancelled', 'rejected'].contains(status));
      }
    },
  );
}
