import 'dart:convert';
import 'dart:typed_data';

import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/services/api_service.dart';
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
}
