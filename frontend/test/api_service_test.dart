import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:frontend/services/api_service.dart';
import 'package:http/http.dart' as http;
import 'package:http/testing.dart';

void main() {
  test('loads unread notifications and marks one as read', () async {
    final requests = <http.Request>[];
    final client = MockClient((request) async {
      requests.add(request);
      if (request.method == 'PUT') return http.Response('{}', 200);
      return http.Response(
        jsonEncode({
          'items': [
            {
              'id': 7,
              'order_id': 42,
              'notification_type': 'order_status',
              'title': 'Sipariş güncellendi',
              'message': 'Halılar teslim alındı.',
              'is_read': false,
              'created_at': '2026-11-29T10:00:00Z',
            },
          ],
        }),
        200,
        headers: {'content-type': 'application/json; charset=utf-8'},
      );
    });
    addTearDown(client.close);
    final api = ApiService(client: client)..token = 'customer-token';

    final notifications = await api.getNotifications(unreadOnly: true);
    expect(notifications.single.id, 7);
    expect(notifications.single.title, 'Sipariş güncellendi');
    await api.markNotificationRead(7);

    final listUrl = Uri.parse('${ApiService.baseUrl}/api/notifications');
    expect(requests.first.url.path, listUrl.path);
    expect(requests.first.url.origin, listUrl.origin);
    expect(requests.first.url.queryParameters, {
      'limit': '100',
      'unread': 'true',
    });
    expect(requests.last.method, 'PUT');
    expect(requests.last.url.path, '/api/notifications/7/read');
    for (final request in requests) {
      expect(request.headers['authorization'], 'Bearer customer-token');
    }
  });

  test('reads an order draft through the injected HTTP client', () async {
    final client = MockClient((request) async {
      expect(request.method, 'GET');
      expect(request.url.path, '/api/orders/42/reorder');
      return http.Response(
        jsonEncode({
          'vendor_id': 3,
          'items': [
            {
              'carpet_id': 6,
              'extra_service_ids': [11],
              'unavailable_extra_service_ids': [],
            },
          ],
          'archived_carpet_ids': [9],
        }),
        200,
      );
    });
    addTearDown(client.close);

    final draft = await (ApiService(
      client: client,
    )..token = 'customer-token').getReorderDraft(42);

    expect(draft.vendorId, 3);
    expect(draft.extrasByCarpet, {
      6: [11],
    });
    expect(draft.hasSkipped, isTrue);
  });
}
