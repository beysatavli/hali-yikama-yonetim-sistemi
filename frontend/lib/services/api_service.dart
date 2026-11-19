import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:shared_preferences/shared_preferences.dart';

import '../models/user.dart';
import '../models/vendor.dart';
import '../models/price.dart';
import '../models/carpet.dart';
import '../models/order.dart';
import '../models/appointment.dart';
import '../models/estimate.dart';
import '../models/extra_service.dart';
import '../models/evidence_observation.dart';
import '../models/place.dart';
import '../models/quote.dart';
import '../models/stain.dart';

class ApiException implements Exception {
  final String message;

  ApiException(this.message);
}

final api = ApiService(); //it's created once the first time it's used and every screen gets the same object, same token

class ApiService {
  static const maxPhotoBytes = 10 * 1024 * 1024;
  static const photoTypes = {'image/jpeg', 'image/png', 'image/webp'};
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

  Future<http.Response> _evidenceRequest(http.BaseRequest request) async {
    request.followRedirects = false;
    request.headers['Authorization'] = 'Bearer $token';
    final response = await http.Response.fromStream(await _client.send(request));
    if (response.statusCode >= 200 && response.statusCode < 300) return response;
    const fallback = 'Fotoğraf işlemi tamamlanamadı.';
    try {
      final detail = (jsonDecode(utf8.decode(response.bodyBytes)) as Map)['detail'];
      if (detail is String) throw ApiException(detail);
    } on FormatException {
      throw ApiException(fallback);
    } on TypeError {
      throw ApiException(fallback);
    }
    throw ApiException(fallback);
  }

  Future<List<EvidenceBundle>> getEvidence({
    required int id,
    required bool quote,
  }) async {
    final resource = quote ? 'quote' : 'order-item';
    final response = await _evidenceRequest(
      http.Request('GET', Uri.parse('$baseUrl/api/evidence/$resource/$id')),
    );
    final result = jsonDecode(utf8.decode(response.bodyBytes)) as Map<String, dynamic>;
    if (!quote) return [EvidenceBundle.fromJson(result, itemId: id)];
    return [
      for (final item in result['items'] as List)
        EvidenceBundle.fromJson(item, itemId: item['order_item_id'] as int),
    ];
  }

  Future<List<StainType>> getEvidenceStainTypes() async {
    final response = await _evidenceRequest(http.Request(
      'GET', Uri.parse('$baseUrl/api/evidence/stain-types'),
    ));
    final rows = jsonDecode(utf8.decode(response.bodyBytes)) as List;
    return rows.map((row) => StainType.fromJson(row)).toList();
  }

  Future<void> addEvidenceStain(int itemId, StainDraft stain) =>
      _postEvidence('order-item/$itemId/stains', stain.toJson());

  Future<void> addEvidenceDamage(int itemId, Map<String, dynamic> damage) =>
      _postEvidence('order-item/$itemId/damages', damage);

  Future<void> linkEvidencePhoto(int photoId, EvidenceObservation entry) =>
      _postEvidence('photos/$photoId/links', {entry.field: entry.id});

  Future<void> _postEvidence(String path, Map<String, dynamic> body) async {
    final request = http.Request('POST', Uri.parse('$baseUrl/api/evidence/$path'))
      ..headers['Content-Type'] = 'application/json'
      ..body = jsonEncode(body);
    await _evidenceRequest(request);
  }

  Future<Uint8List> getEvidencePhoto(int id) async {
    final response = await _evidenceRequest(
      http.Request('GET', Uri.parse('$baseUrl/api/evidence/photos/$id/content')),
    );
    if (!photoTypes.contains(response.headers['content-type']) ||
        response.bodyBytes.isEmpty ||
        response.bodyBytes.length > maxPhotoBytes) {
      throw ApiException('Fotoğraf içeriği geçersiz.');
    }
    return response.bodyBytes;
  }

  Future<void> uploadCustomerPhoto(
    int itemId,
    Uint8List bytes,
    String filename,
    String mimeType,
  ) async {
    if (bytes.isEmpty || bytes.length > maxPhotoBytes || !photoTypes.contains(mimeType)) {
      throw ApiException('En fazla 10 MiB boyutunda JPEG, PNG veya WebP seçin.');
    }
    final request = http.MultipartRequest(
      'POST',
      Uri.parse('$baseUrl/api/evidence/order-item/$itemId/photos'),
    )..fields['phase'] = 'customer';
    request.files.add(http.MultipartFile.fromBytes(
      'file',
      bytes,
      filename: filename,
      contentType: http.MediaType.parse(mimeType),
    ));
    await _evidenceRequest(request);
  }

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
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('token', token!);
    return user;
  }

  Future<AppUser?> restoreSession() async {
    final prefs = await SharedPreferences.getInstance();
    final savedToken = prefs.getString('token');
    if (savedToken == null) return null;

    try {
      final response = await _client.get(
        Uri.parse('$baseUrl/api/users/me'),
        headers: {'Authorization': 'Bearer $savedToken'},
      );

      if (response.statusCode != 200) {
        await prefs.remove('token');
        return null;
      }

      final user = AppUser.fromJson(
        jsonDecode(utf8.decode(response.bodyBytes)),
      );
      if (!user.isCustomer) {
        await prefs.remove('token');
        return null;
      }

      token = savedToken;
      currentUser = user;
      return user;
    } catch (e) {
      return null;
    }
  }

  Future<void> register({
    required String fullName,
    required String phoneNumber,
    String? email,
    required String password,
  }) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/users/'),
      headers: {'Content-Type': 'application/json'},
      body: jsonEncode({
        'full_name': fullName,
        'phone_number': phoneNumber,
        'email': ?email,
        'password': password,
      }),
    );

    if (response.statusCode != 200) {
      final data = jsonDecode(utf8.decode(response.bodyBytes));
      final detail = data['detail'];
      throw ApiException(
        detail is String ? detail : 'Bilgilerinizi kontrol edin.',
      );
    }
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
      throw ApiException('Halı türleri yüklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => CarpetType.fromJson(item)).toList();
  }

  Future<List<VendorPrice>> getVendorPrices(int vendorId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendor-services/$vendorId'),
    );

    if (response.statusCode != 200) {
      throw ApiException('Fiyatlar yüklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => VendorPrice.fromJson(item)).toList();
  }

  Future<void> logout() async {
    // forgets the token and user, so the next person on the phone cant use the old login
    token = null;
    currentUser = null;
    final prefs = await SharedPreferences.getInstance();
    await prefs.remove('token');
  }

  Future<List<Carpet>> getMyCarpets() async {
    final response = await _client.get(
      Uri.parse(
        '$baseUrl/api/carpets/customer/${currentUser!.id}',
      ), //puts the user id into the address
      headers: _authHeaders,
    );

    if (response.statusCode != 200) {
      throw ApiException('Halılar yüklenemedi.');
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

  Future<Carpet> updateCarpet(
    int carpetId, {
    required String name,
    int? carpetTypeId,
    double? widthM,
    double? lengthM,
    String? color,
  }) async {
    final response = await _client.put(
      //POST creates, PATCH changes some fields, PUT replaces the whole thing
      Uri.parse('$baseUrl/api/carpets/$carpetId'),
      headers: _authHeaders,
      body: jsonEncode({
        'name': name,
        'carpet_type_id': carpetTypeId,
        'width_m': widthM,
        'length_m': lengthM,
        'color': color,
      }),
    );

    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      //200 and not 201, because nothing new is created
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Halı güncellenemedi.');
    }
    return Carpet.fromJson(data); //returns updated carpet, backend recalculates sqm and we use its answer instead of computing it ourselves.
  }

  Future<Order> createOrder({
    required int vendorId,
    required List<int> carpetIds,
    required Map<String, String> address, //comes in as a ready-made map, the screen builds it, this functions only sends it
    String? note,
  }) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/orders/'),
      headers: _authHeaders,
      body: jsonEncode({
        'vendor_id': vendorId,
        'customer_note': note,
        'pickup_address': address, //sends the same map twice
        'delivery_address': address, //one address for both
        'items': [
          for (final id in carpetIds)
            {
              'carpet_id': id,
            }, //build json data instead of widgets, the shape backend expects
        ],
      }),
    );

    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 201) {
      throw ApiException(data['detail'].toString());
    }
    return Order.fromJson(data);
  }

  Future<List<Order>> getMyOrders() async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/orders/customer/${currentUser!.id}'),
      headers: _authHeaders,
    );

    if (response.statusCode != 200) {
      throw ApiException('Siparişler yüklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => Order.fromJson(item)).toList();
  }

  Future<Order> getOrder(int orderId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/orders/$orderId'),
      headers: _authHeaders,
    );

    if (response.statusCode != 200) {
      throw ApiException('Sipariş yüklenemedi.');
    }
    return Order.fromJson(jsonDecode(utf8.decode(response.bodyBytes)));
  }

  Future<List<TimeSlot>> getTimeSlots(int vendorId, {String? type}) async {
    final filter = type == null ? '' : '?slot_type=$type';
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendor-time-slots/vendor/$vendorId$filter'),
      headers: _authHeaders,
    );

    if (response.statusCode != 200) {
      throw ApiException('Uygun saatler yüklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => TimeSlot.fromJson(item)).toList();
  }

  Future<Appointment> bookAppointment(
    int orderId,
    int slotId,
    String type,
  ) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/appointments/'),
      headers: _authHeaders,
      body: jsonEncode({
        'order_id': orderId,
        'appointment_type': type,
        'time_slot_id': slotId,
      }),
    );

    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 201) {
      throw ApiException(data['detail'].toString());
    }
    return Appointment.fromJson(data);
  }

  Future<List<Appointment>> getAppointments(int orderId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/appointments/order/$orderId'),
      headers: _authHeaders,
    );

    if (response.statusCode != 200) {
      throw ApiException('Randevular yüklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => Appointment.fromJson(item)).toList();
  }

  Future<void> answerAppointment(int appointmentId, bool accept) =>
      _setAppointmentStatus(appointmentId, accept ? 'confirmed' : 'rejected');

  Future<void> cancelAppointment(int appointmentId) =>
      _setAppointmentStatus(appointmentId, 'cancelled');

  Future<void> _setAppointmentStatus(int appointmentId, String status) async {
    final response = await _client.patch(
      Uri.parse('$baseUrl/api/appointments/$appointmentId/status'),
      headers: _authHeaders,
      body: jsonEncode({'status': status}),
    );

    if (response.statusCode != 200) {
      final data = jsonDecode(utf8.decode(response.bodyBytes));
      throw ApiException(data['detail'].toString());
    }
  }

  Future<List<Quote>> getQuotes(int orderId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/quotes/order/$orderId'),
      headers: _authHeaders,
    );

    if (response.statusCode != 200) {
      throw ApiException('Fiyat teklifleri yüklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => Quote.fromJson(item)).toList();
  }

  Future<void> decideQuote(int quoteId, bool accept, {String? reason}) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/quotes/$quoteId/decision'),
      headers: _authHeaders,
      body: jsonEncode({
        'decision': accept ? 'accepted' : 'rejected',
        'reason': ?reason,
      }),
    );

    if (response.statusCode != 200) {
      final data = jsonDecode(utf8.decode(response.bodyBytes));
      throw ApiException(data['detail'].toString());
    }
  }

  Future<List<Stain>> getStains(int orderItemId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/stains/order-item/$orderItemId'),
      headers: _authHeaders,
    );

    if (response.statusCode != 200) {
      throw ApiException('Leke bilgileri yüklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => Stain.fromJson(item)).toList();
  }

  Future<void> addStain(int orderItemId, StainDraft stain) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/stains/order-item/$orderItemId'),
      headers: _authHeaders,
      body: jsonEncode(stain.toJson()),
    );

    if (response.statusCode != 201) {
      final data = jsonDecode(utf8.decode(response.bodyBytes));
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Leke kaydedilemedi.');
    }
  }

  Future<List<Place>> getCities() async {
    final response = await _client.get(Uri.parse('$baseUrl/api/locations/cities'));
    if (response.statusCode != 200) throw ApiException('İller yüklenemedi.');
    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => Place.fromJson(item)).toList();
  }

  Future<List<Place>> getDistricts(int cityId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/locations/cities/$cityId/districts?limit=200'),
    );
    if (response.statusCode != 200) throw ApiException('İlçeler yüklenemedi.');
    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => Place.fromJson(item)).toList();
  }

  Future<List<ExtraService>> getExtraServices(int vendorId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/extra-services/vendor/$vendorId'),
    );
    if (response.statusCode != 200) {
      throw ApiException('Ek hizmetler yüklenemedi.');
    }
    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data
        .where((item) => item['is_active'] == true)
        .map((item) => ExtraService.fromJson(item))
        .toList();
  }

  Future<PriceEstimate> previewOrder(Map<String, dynamic> body) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/orders/preview'),
      headers: _authHeaders,
      body: jsonEncode(body),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Fiyat hesaplanamadı.');
    }
    return PriceEstimate.fromJson(data);
  }

  Future<Order> createOrderWithEstimate(
    Map<String, dynamic> body,
    String previewToken,
  ) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/orders/with-estimate'),
      headers: _authHeaders,
      body: jsonEncode({...body, 'preview_token': previewToken}),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 201) {
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Sipariş oluşturulamadı.');
    }
    return Order.fromJson(data['order']);
  }
}
