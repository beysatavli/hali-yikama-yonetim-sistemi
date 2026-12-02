import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/services/api_service.dart';
import 'package:frontend/services/timeout_client.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';
import 'package:shared_preferences/shared_preferences.dart';

http.Response jsonResponse(Object body, int status) {
  return http.Response(
    jsonEncode(body),
    status,
    headers: {'content-type': 'application/json; charset=utf-8'},
  );
}

void main() {
  test('login sends the phone and password and keeps the token', () async {
    SharedPreferences.setMockInitialValues({});
    late http.Request sent;
    final service = ApiService(
      client: MockClient((request) async {
        sent = request;
        return jsonResponse({
          'access_token': 'abc',
          'user': {
            'id': 3,
            'full_name': 'Ayşe Yılmaz',
            'phone_number': '5551112233',
            'roles': ['customer'],
          },
        }, 200);
      }),
    );

    final user = await service.login('5551112233', 'gizli123');

    expect(sent.method, 'POST');
    expect(sent.url.path, '/api/auth/login');
    expect(jsonDecode(sent.body), {
      'phone_number': '5551112233',
      'password': 'gizli123',
    });
    expect(user.id, 3);
    expect(service.token, 'abc');
  });

  test('login shows the backend message when the password is wrong', () {
    final service = ApiService(
      client: MockClient(
        (request) async => jsonResponse({
          'detail': 'Telefon numarası veya şifre hatalı.',
        }, 401),
      ),
    );

    expect(
      service.login('5551112233', 'yanlis'),
      throwsA(
        isA<ApiException>().having(
          (e) => e.message,
          'message',
          'Telefon numarası veya şifre hatalı.',
        ),
      ),
    );
  });

  test('protected requests carry the token', () async {
    late http.Request sent;
    final service = ApiService(
      client: MockClient((request) async {
        sent = request;
        return jsonResponse([
          {'channel': 'email', 'enabled': false},
          {'channel': 'sms', 'enabled': true},
        ], 200);
      }),
    );
    service.token = 'abc';

    final channels = await service.getNotificationChannels();

    expect(sent.headers['Authorization'], 'Bearer abc');
    expect(channels, {'email': false, 'sms': true});
  });

  test('photo upload goes through the same client', () async {
    late http.BaseRequest sent;
    final service = ApiService(
      client: MockClient((request) async {
        sent = request;
        return jsonResponse({'id': 1}, 201);
      }),
    );
    service.token = 'abc';
    final jpeg = Uint8List.fromList([0xFF, 0xD8, ...List.filled(10, 0)]);

    await service.uploadPhoto(5, jpeg, '');

    expect(sent.url.path, '/api/evidence/order-item/5/photos');
    expect(sent.headers['Authorization'], 'Bearer abc');
  });

  test('review photos go to the order review', () async {
    late http.BaseRequest sent;
    final service = ApiService(
      client: MockClient((request) async {
        sent = request;
        return jsonResponse({'id': 1}, 201);
      }),
    );
    service.token = 'abc';
    final jpeg = Uint8List.fromList([0xFF, 0xD8, ...List.filled(10, 0)]);

    await service.uploadReviewPhoto(3, jpeg);

    expect(sent.url.path, '/api/orders/3/review/photos');
    expect(sent.headers['Authorization'], 'Bearer abc');
  });

  test('a carpet without a reminder gives null', () async {
    final service = ApiService(
      client: MockClient((request) async => http.Response('null', 200)),
    );
    service.token = 'abc';

    expect(await service.getReminder(4), null);
  });

  test('a request that takes too long is stopped', () {
    final client = TimeoutClient(
      MockClient((request) async {
        await Future.delayed(const Duration(milliseconds: 200));
        return http.Response('[]', 200);
      }),
      limit: const Duration(milliseconds: 20),
    );

    expect(
      client.get(Uri.parse('http://test/api/vendors/')),
      throwsA(isA<TimeoutException>()),
    );
  });

  test('compare sends every firm and reads the totals', () async {
    late http.Request sent;
    final service = ApiService(
      client: MockClient((request) async {
        sent = request;
        return jsonResponse({
          'items': [
            {
              'vendor_id': 2,
              'company_name': 'Parlak Halı',
              'average_rating': 4.5,
              'review_count': 3,
              'estimated_service_days': 3,
              'price_per_sqm': '100.00',
              'pickup_fee': '50.00',
              'delivery_fee': '50.00',
              'minimum_order_amount': '300.00',
              'estimated_total_amount': '700.00',
              'below_minimum': false,
              'campaigns': [],
            },
          ],
          'unavailable_vendor_ids': [5],
        }, 200);
      }),
    );

    final result = await service.compareVendors([2, 5], 1, 3, 6);

    expect(sent.url.path, '/api/vendors/compare');
    expect(sent.url.queryParametersAll['vendor_ids'], ['2', '5']);
    expect(sent.url.queryParameters['area_sqm'], '6.0');
    expect(result.items.single.total, 700);
    expect(result.items.single.detailLines[1], 'Alım + teslimat: 100 TL');
    expect(result.unavailableIds, [5]);
  });

  test('platform settings read support contacts and maintenance', () async {
    late http.Request sent;
    final service = ApiService(
      client: MockClient((request) async {
        sent = request;
        return jsonResponse({
          'platform_name': 'Halı Yıkama',
          'support_email': 'destek@hali.test',
          'support_phone': '',
          'maintenance_mode': true,
          'minimum_order_amount': '0.00',
        }, 200);
      }),
    );

    final settings = await service.getPlatformSettings();

    expect(sent.url.path, '/api/platform/settings');
    expect(settings.supportEmail, 'destek@hali.test');
    expect(settings.supportPhone, '');
    expect(settings.maintenance, true);
  });

  test('uploads and analysis get more time than reading', () {
    final client = TimeoutClient(http.Client());
    Duration limit(String method, String path) =>
        client.limitFor(http.Request(method, Uri.parse('http://test$path')));

    expect(limit('GET', '/api/orders/1').inSeconds, 15);
    expect(limit('POST', '/api/orders/preview').inSeconds, 30);
    expect(limit('POST', '/api/evidence/photos/1/analyses').inSeconds, 90);
  });

  test('carpet photos ask for consent and upload without an order', () async {
    final sent = <http.BaseRequest>[];
    final service = ApiService(
      client: MockClient((request) async {
        sent.add(request);
        if (request.method == 'GET') {
          return jsonResponse({
            'carpet_id': 4,
            'consent_version': '1',
            'consent_text': 'Fotoğrafları saklayabiliriz.',
            'decision': null,
            'recorded_at': null,
          }, 200);
        }
        if (request.method == 'PUT') {
          return jsonResponse({
            'carpet_id': 4,
            'consent_version': '1',
            'consent_text': 'Fotoğrafları saklayabiliriz.',
            'decision': 'granted',
            'recorded_at': '2026-12-01T20:00:00Z',
          }, 200);
        }
        return jsonResponse({'id': 31, 'carpet_id': 4}, 201);
      }),
    );
    service.token = 'abc';
    final jpeg = Uint8List.fromList([0xFF, 0xD8, ...List.filled(10, 0)]);

    final consent = await service.getCarpetConsent(4, 'ai');
    await service.grantCarpetConsent(4, 'ai', consent.version);
    final photoId = await service.uploadCarpetPhoto(4, jpeg);

    expect(consent.granted, false);
    expect(sent[0].url.path, '/api/evidence/carpet/4/ai-consent');
    expect(jsonDecode((sent[1] as http.Request).body), {
      'decision': 'granted',
      'consent_version': '1',
    });
    expect(sent[2].url.path, '/api/evidence/carpet/4/photos');
    expect(photoId, 31);
  });
}
