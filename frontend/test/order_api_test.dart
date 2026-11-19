import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/models/order.dart';
import 'package:frontend/models/stain.dart';
import 'package:frontend/services/api_service.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

http.Response jsonResponse(Object data, {int status = 200}) => http.Response(
  jsonEncode(data),
  status,
  headers: {'content-type': 'application/json; charset=utf-8'},
);

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();
  setUp(() => SharedPreferences.setMockInitialValues({}));

  test(
    'photo links distinguish a stain and a damage with the same id',
    () async {
      final service = ApiService(
        client: MockClient((request) async {
          expect(request.headers['Authorization'], 'Bearer demo-token');
          if (request.method == 'GET') {
            expect(request.url.path, '/api/evidence/quote/4');
            return jsonResponse({
              'items': [
                {
                  'order_item_id': 8,
                  'inspection_id': 3,
                  'photos': [],
                  'stains': [
                    {
                      'id': 1,
                      'source': 'facility',
                      'inspection_id': 3,
                      'stain_type_name': 'Kahve',
                      'quantity': 2,
                    },
                  ],
                  'damages': [
                    {
                      'id': 1,
                      'source': 'facility',
                      'inspection_id': 3,
                      'damage_type': 'tear',
                    },
                  ],
                  'links': [
                    {'photo_id': 7, 'stain_id': 1, 'damage_id': null},
                  ],
                },
              ],
            });
          }
          expect(request.url.path, '/api/evidence/photos/7/links');
          expect(jsonDecode(request.body), {'damage_id': 1});
          return jsonResponse({}, status: 201);
        }),
      )..token = 'demo-token';

      final bundle = (await service.getEvidence(id: 4, quote: true)).single;
      expect(bundle.itemId, 8);
      expect(bundle.inspectionId, 3);
      expect(bundle.isLinked(bundle.observations.first, photoId: 7), isTrue);
      expect(bundle.isLinked(bundle.observations.last, photoId: 7), isFalse);
      await service.linkEvidencePhoto(7, bundle.observations.last);
    },
  );

  test(
    'saved customer session is restored through the configured client',
    () async {
      SharedPreferences.setMockInitialValues({'token': 'saved-token'});
      final service = ApiService(
        client: MockClient((request) async {
          expect(request.url, Uri.parse('${ApiService.baseUrl}/api/users/me'));
          expect(request.headers['Authorization'], 'Bearer saved-token');
          return jsonResponse({
            'id': 7,
            'full_name': 'Demo Müşteri',
            'phone_number': '5552000001',
            'roles': ['customer'],
          });
        }),
      );

      final user = await service.restoreSession();
      expect(user?.id, 7);
      expect(service.currentUser, same(user));
      expect(service.token, 'saved-token');
    },
  );

  test('expired or non-customer sessions clear the saved token', () async {
    for (final response in [
      jsonResponse({'detail': 'Token geçersiz'}, status: 401),
      jsonResponse({
        'id': 7,
        'full_name': 'Firma Kullanıcısı',
        'phone_number': '5552000001',
        'roles': ['vendor_owner'],
      }),
    ]) {
      SharedPreferences.setMockInitialValues({'token': 'invalid-token'});
      final service = ApiService(client: MockClient((_) async => response));
      expect(await service.restoreSession(), isNull);
      expect(service.token, isNull);
      expect(
        (await SharedPreferences.getInstance()).getString('token'),
        isNull,
      );
    }
  });

  test(
    'stain listing and creation preserve the order item and customer fields',
    () async {
      final service = ApiService(
        client: MockClient((request) async {
          expect(
            request.url,
            Uri.parse('${ApiService.baseUrl}/api/stains/order-item/21'),
          );
          expect(request.headers['Authorization'], 'Bearer customer-token');
          if (request.method == 'GET') {
            return jsonResponse([
              {
                'id': 3,
                'stain_type_id': 16,
                'custom_type_name': 'Çikolata',
                'quantity': 2,
                'severity': 'medium',
                'position_description': 'Sol köşe',
              },
            ]);
          }
          expect(request.method, 'POST');
          expect(jsonDecode(request.body), {
            'stain_type_id': 16,
            'custom_type_name': 'Çikolata',
            'quantity': 2,
            'severity': 'medium',
            'position_description': 'Sol köşe',
          });
          return jsonResponse({}, status: 201);
        }),
      )..token = 'customer-token';

      final stain = (await service.getStains(21)).single;
      expect(stain.typeName, 'Çikolata');
      expect(stain.quantity, 2);
      await service.addStain(
        21,
        StainDraft(
          stainTypeId: 16,
          customTypeName: 'Çikolata',
          quantity: 2,
          severity: 'medium',
          position: 'Sol köşe',
        ),
      );
    },
  );

  test(
    'stain empty lists and server errors remain visible to the caller',
    () async {
      final empty = ApiService(
        client: MockClient((_) async => jsonResponse([])),
      );
      expect(await empty.getStains(21), isEmpty);
      final failed = ApiService(
        client: MockClient(
          (_) async => jsonResponse({
            'detail': 'Sipariş halısı bulunamadı.',
          }, status: 404),
        ),
      );
      await expectLater(failed.getStains(21), throwsA(isA<ApiException>()));
      await expectLater(
        failed.addStain(
          21,
          StainDraft(
            stainTypeId: 1,
            customTypeName: null,
            quantity: 1,
            severity: null,
            position: null,
          ),
        ),
        throwsA(
          isA<ApiException>().having(
            (error) => error.message,
            'message',
            'Sipariş halısı bulunamadı.',
          ),
        ),
      );
    },
  );

  test(
    'Selma order submission preserves carpets, address and customer note',
    () async {
      final address = {
        'recipient_name': 'Demo Müşteri',
        'city_name': 'İstanbul',
      };
      final service = ApiService(
        client: MockClient((request) async {
          expect(request.method, 'POST');
          expect(request.url, Uri.parse('${ApiService.baseUrl}/api/orders/'));
          expect(request.headers['Authorization'], 'Bearer demo-token');
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          expect(body['vendor_id'], 12);
          expect(body['items'], [
            {'carpet_id': 7},
            {'carpet_id': 8},
          ]);
          expect(body['pickup_address'], address);
          expect(body['delivery_address'], address);
          expect(body['customer_note'], 'Kapıyı çalın');
          return jsonResponse({
            'id': 15,
            'vendor_id': 12,
            'status': 'pending',
            'created_at': '2026-11-15T10:00:00+03:00',
            'items': [
              {'id': 1, 'carpet_id': 7, 'declared_name': 'Salon'},
              {'id': 2, 'carpet_id': 8, 'declared_name': 'Koridor'},
            ],
          }, status: 201);
        }),
      )..token = 'demo-token';
      final order = await service.createOrder(
        vendorId: 12,
        carpetIds: [7, 8],
        address: address,
        note: 'Kapıyı çalın',
      );
      expect(order, isA<Order>());
      expect(order.id, 15);
      expect(order.itemCount, 2);
      expect(order.statusText, 'Sipariş alındı');
    },
  );

  test(
    'a full pickup slot can be retried on the same existing order',
    () async {
      var calls = 0;
      final service = ApiService(
        client: MockClient((request) async {
          expect(request.method, 'POST');
          expect(request.url.path, '/api/appointments/');
          expect(request.headers['Authorization'], 'Bearer demo-token');
          final body = jsonDecode(request.body) as Map<String, dynamic>;
          expect(body['order_id'], 15);
          expect(body['appointment_type'], 'pickup');
          calls++;
          expect(body['time_slot_id'], calls == 1 ? 4 : 5);
          if (calls == 1) {
            return jsonResponse({'detail': 'Saat aralığı doldu.'}, status: 409);
          }
          return jsonResponse({
            'id': 9,
            'time_slot_id': 5,
            'appointment_type': 'pickup',
            'status': 'requested',
            'proposal_source': 'customer',
          }, status: 201);
        }),
      )..token = 'demo-token';
      await expectLater(
        service.bookAppointment(15, 4, 'pickup'),
        throwsA(
          isA<ApiException>().having(
            (error) => error.message,
            'message',
            'Saat aralığı doldu.',
          ),
        ),
      );
      final appointment = await service.bookAppointment(15, 5, 'pickup');
      expect(appointment.id, 9);
      expect(appointment.isActive, isTrue);
      expect(calls, 2);
    },
  );

  test(
    'pickup, delivery and return slot requests preserve type and timezone',
    () async {
      for (final type in ['pickup', 'delivery', 'return']) {
        final service = ApiService(
          client: MockClient((request) async {
            expect(request.url.path, '/api/vendor-time-slots/vendor/12');
            expect(request.url.queryParameters, {'slot_type': type});
            return jsonResponse([
              {
                'id': 4,
                'slot_type': type,
                'remaining_capacity': 3,
                'starts_at': '2026-11-15T10:00:00+03:00',
                'ends_at': '2026-11-15T12:00:00+03:00',
              },
            ]);
          }),
        );
        final slot = (await service.getTimeSlots(12, type: type)).single;
        expect(slot.slotType, type);
        expect(slot.startsAt.toUtc().hour, 7);
        expect(slot.endsAt.difference(slot.startsAt), const Duration(hours: 2));
      }
    },
  );

  test(
    'vendor proposal decisions and cancellation use appointment status API',
    () async {
      final statuses = <String>[];
      final service = ApiService(
        client: MockClient((request) async {
          expect(request.method, 'PATCH');
          expect(request.url.path, '/api/appointments/9/status');
          expect(request.headers['Authorization'], 'Bearer demo-token');
          statuses.add(jsonDecode(request.body)['status'] as String);
          return jsonResponse({});
        }),
      )..token = 'demo-token';
      await service.answerAppointment(9, true);
      await service.answerAppointment(9, false);
      await service.cancelAppointment(9);
      expect(statuses, ['confirmed', 'rejected', 'cancelled']);
    },
  );

  test(
    'final quote approval and rejection preserve the optional reason',
    () async {
      final decisions = <Map<String, dynamic>>[];
      final service = ApiService(
        client: MockClient((request) async {
          expect(request.method, 'POST');
          expect(request.url.path, '/api/quotes/3/decision');
          expect(request.headers['Authorization'], 'Bearer demo-token');
          decisions.add(jsonDecode(request.body) as Map<String, dynamic>);
          return jsonResponse({});
        }),
      )..token = 'demo-token';
      await service.decideQuote(3, true);
      await service.decideQuote(3, false, reason: 'Bütçemi aşıyor');
      expect(decisions, [
        {'decision': 'accepted'},
        {'decision': 'rejected', 'reason': 'Bütçemi aşıyor'},
      ]);
    },
  );

  test(
    'registration and login use the configured API and retain the session',
    () async {
      final paths = <String>[];
      final service = ApiService(
        client: MockClient((request) async {
          expect(request.url.origin, Uri.parse(ApiService.baseUrl).origin);
          paths.add(request.url.path);
          if (request.url.path == '/api/users/') {
            expect(jsonDecode(request.body)['full_name'], 'Demo Müşteri');
            return jsonResponse({});
          }
          expect(request.url.path, '/api/auth/login');
          return jsonResponse({
            'access_token': 'new-token',
            'user': {
              'id': 7,
              'full_name': 'Demo Müşteri',
              'phone_number': '5552000001',
              'roles': ['customer'],
            },
          });
        }),
      );
      await service.register(
        fullName: 'Demo Müşteri',
        phoneNumber: '5552000001',
        password: 'test-password',
      );
      final user = await service.login('5552000001', 'test-password');
      expect(paths, ['/api/users/', '/api/auth/login']);
      expect(user.id, 7);
      expect(service.currentUser, same(user));
      expect(service.token, 'new-token');
      expect(
        (await SharedPreferences.getInstance()).getString('token'),
        'new-token',
      );
      await service.logout();
      expect(service.token, isNull);
      expect(service.currentUser, isNull);
      expect(
        (await SharedPreferences.getInstance()).getString('token'),
        isNull,
      );
    },
  );
}
