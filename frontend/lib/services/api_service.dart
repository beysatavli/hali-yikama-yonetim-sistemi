import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/user.dart';
import '../models/vendor.dart';
import '../models/price.dart';
import '../models/carpet.dart';
import '../models/order.dart';

class ApiException implements Exception {
  final String message;

  ApiException(this.message);
}

final api = ApiService(); //it's created once the first time it's used and every screen gets the same object, same token

class ApiService {
  static const String baseUrl = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'http://localhost:8000',
  );
  final http.Client _client;
  ApiService({http.Client? client}) : _client = client ?? http.Client();

  String? token;

  AppUser? currentUser; //remembers who's logged in, needed for their id

  Map<String, String> get _authHeaders => {
    //builds headers for protected requests
    'Content-Type': 'application/json',
    'Authorization': 'Bearer $token', //std way to show token. bearer -> whoever carries this pass
  };

  Future<AppUser> login(String phoneNumber, String password) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/auth/login'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({'phone_number': phoneNumber, 'password': password}),
    ); //final response

    final data = jsonDecode(utf8.decode(response.bodyBytes));

    if (response.statusCode != 200) {
      throw ApiException(data['detail'].toString());
    }

    final user = AppUser.fromJson(data['user']);
    if (!user.isCustomer) {
      throw ApiException('Bu uygulama sadece müşteri kullanıcılar içindir.');
    }

    token = data['access_token'];
    currentUser = user;
    return user;
  }

  Future<List<Vendor>> getVendors() async {
    //means "later i will give you a list of firms"
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendors/'),
    ); // getting data

    if (response.statusCode != 200) {
      throw ApiException('Firmalar yüklenemedi.');
    }

    final List data = jsonDecode(
      utf8.decode(response.bodyBytes),
    ); // returns a json list
    return data.map((item) => Vendor.fromJson(item)).toList(); //turns each json firm into a vendor. toList() collects the results in a new list
  }

  Future<List<CarpetType>> getCarpetTypes() async {
    final response = await _client.get(Uri.parse('$baseUrl/api/carpet-types/'));

    if (response.statusCode != 200) {
      throw ApiException('Hali turleri yuklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => CarpetType.fromJson(item)).toList();
  }

  Future<List<VendorPrice>> getVendorPrices(int vendorId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendor-services/$vendorId'),
    );

    if (response.statusCode != 200) {
      throw ApiException('Fiyatlar yuklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => VendorPrice.fromJson(item)).toList();
  }

  void logout() {
    // forgets the token and user, so the next person on the phone cant use the old login
    token = null;
    currentUser = null;
  }

  Future<List<Carpet>> getMyCarpets() async {
    final response = await _client.get(
      Uri.parse(
        '$baseUrl/api/carpets/customer/${currentUser!.id}',
      ), //puts the user id into the address
      headers: _authHeaders,
    );

    if (response.statusCode != 200) {
      throw ApiException('Halilar yuklenemedi.');
    }
    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => Carpet.fromJson(item)).toList();
  }

  Future<Carpet> createCarpet({
    required String name,
    int? carpetTypeId,
    double? widthM,
    double? lenghtM,
    String? color,
  }) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/carpets/'),
      headers: _authHeaders, // makes the requests 'logged in'
      body: jsonEncode({
        'name': name,
        'carpet_type_id': carpetTypeId,
        'width_m': widthM,
        'length_m': lenghtM,
        'color': color,
      }),
    );

    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 201) {
      throw ApiException(data['detail'].toString());
    }
    return Carpet.fromJson(data);
  }

  Future<dynamic> _request(
    String path, {
    String method = 'GET',
    Object? body,
  }) async {
    http.Response response;
    try {
      final uri = Uri.parse('$baseUrl$path');
      response = switch (method) {
        'POST' => await _client.post(
          uri,
          headers: _authHeaders,
          body: jsonEncode(body),
        ),
        'PATCH' => await _client.patch(
          uri,
          headers: _authHeaders,
          body: jsonEncode(body),
        ),
        _ => await _client.get(uri, headers: _authHeaders),
      };
    } catch (_) {
      throw ApiException(
        'Sunucuya ulaşılamadı. Bağlantıyı kontrol edip tekrar deneyin.',
      );
    }
    dynamic data;
    try {
      data = jsonDecode(utf8.decode(response.bodyBytes));
    } catch (_) {
      throw ApiException('Sunucudan beklenmeyen yanıt alındı.');
    }
    if (response.statusCode < 200 || response.statusCode >= 300) {
      final detail = data is Map ? data['detail'] : null;
      throw ApiException(
        detail is String
            ? detail
            : 'İşlem tamamlanamadı. Bilgilerinizi kontrol edin.',
      );
    }
    return data;
  }

  Future<List<CustomerOrder>> getMyOrders() async {
    final List data = await _request('/api/orders/customer/${currentUser!.id}');
    return data.map((item) => CustomerOrder.fromJson(item)).toList();
  }

  Future<CustomerOrder> getOrder(int id) async =>
      CustomerOrder.fromJson(await _request('/api/orders/$id'));
  Future<List<PickupSlot>> getPickupSlots(int vendorId) async {
    final List data = await _request(
      '/api/vendor-time-slots/vendor/$vendorId?slot_type=pickup',
    );
    return data.map((item) => PickupSlot.fromJson(item)).toList();
  }

  Future<CustomerOrder> createOrder({
    required int vendorId,
    required List<int> carpetIds,
    required Map<String, String> address,
  }) async {
    return CustomerOrder.fromJson(
      await _request(
        '/api/orders/',
        method: 'POST',
        body: {
          'vendor_id': vendorId,
          'pickup_address': address,
          'delivery_address': address,
          'items': carpetIds.map((id) => {'carpet_id': id}).toList(),
        },
      ),
    );
  }

  Future<void> bookPickup(int orderId, int slotId) async {
    await _request(
      '/api/appointments/',
      method: 'POST',
      body: {
        'order_id': orderId,
        'appointment_type': 'pickup',
        'time_slot_id': slotId,
      },
    );
  }

  Future<List<CustomerAppointment>> getAppointments(int orderId) async {
    final List data = await _request('/api/appointments/order/$orderId');
    return data.map((item) => CustomerAppointment.fromJson(item)).toList();
  }

  Future<void> decideAppointment(int id, String status) async {
    await _request(
      '/api/appointments/$id/status',
      method: 'PATCH',
      body: {'status': status},
    );
  }
}
