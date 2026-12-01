import 'dart:convert';
import 'dart:typed_data';

import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../models/user.dart';
import '../models/vendor.dart';
import '../models/vendor_compare.dart';
import '../models/vendor_search.dart';
import '../models/price.dart';
import '../models/carpet.dart';
import '../models/carpet_consent.dart';
import '../models/order.dart';
import '../models/order_policy.dart';
import '../models/address.dart';
import '../models/ai_analysis.dart';
import '../models/campaign.dart';
import '../models/payment.dart';
import '../models/reorder.dart';
import '../models/reminder.dart';
import '../models/app_notification.dart';
import '../models/appointment.dart';
import '../models/delivery_qr.dart';
import '../models/estimate.dart';
import '../models/evidence.dart';
import '../models/extra_service.dart';
import '../models/feedback.dart';
import '../models/passport.dart';
import '../models/place.dart';
import '../models/platform_settings.dart';
import '../models/quote.dart';
import '../models/stain.dart';
import 'timeout_client.dart';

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

  ApiService({http.Client? client})
    : _client = TimeoutClient(client ?? http.Client());

  String? token;

  AppUser? currentUser; //remembers who's logged in, needed for their id

  Map<String, String> get _authHeaders => {
    //builds headers for protected requests
    'Content-Type': 'application/json',
    'Authorization': 'Bearer $token', //std way to show token. bearer -> whoever carries this pass
  };

  Map<String, String> get photoHeaders => {'Authorization': 'Bearer $token'};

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

  Future<List<Carpet>> getMyCarpets({bool includeArchived = false}) async {
    final response = await _client.get(
      Uri.parse(
        '$baseUrl/api/carpets/customer/${currentUser!.id}?include_inactive=$includeArchived',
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

  Future<void> decideQuote(
    int quoteId,
    bool accept, {
    String? reason,
    Map<String, dynamic>? campaign,
  }) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/quotes/$quoteId/decision'),
      headers: _authHeaders,
      body: jsonEncode({
        'decision': accept ? 'accepted' : 'rejected',
        'reason': ?reason,
        'campaign': ?campaign,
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
      body: jsonEncode({
        'stain_type_id': stain.stainTypeId,
        'custom_type_name': ?stain.customTypeName,
        'quantity': stain.quantity,
        'severity': ?stain.severity,
        'position_description': ?stain.position,
      }),
    );

    if (response.statusCode != 201) {
      final data = jsonDecode(utf8.decode(response.bodyBytes));
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Leke kaydedilemedi.');
    }
  }

  Future<List<Place>> getCities() async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/locations/cities'),
    );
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

  Future<List<ServiceArea>> getServiceAreas(int vendorId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendors/$vendorId/service-areas'),
    );
    if (response.statusCode != 200) {
      throw ApiException('Hizmet bölgeleri yüklenemedi.');
    }
    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data
        .where((item) => item['is_active'] == true)
        .map((item) => ServiceArea.fromJson(item))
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
    String? termsVersion,
  ) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/orders/with-estimate'),
      headers: _authHeaders,
      body: jsonEncode({
        ...body,
        'preview_token': previewToken,
        'terms_version': ?termsVersion,
      }),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 201) {
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Sipariş oluşturulamadı.');
    }
    return Order.fromJson(data['order']);
  }

  Future<Carpet> setCarpetArchived(int carpetId, bool archived) async {
    final response = await _client.patch(
      Uri.parse('$baseUrl/api/carpets/$carpetId/active'),
      headers: _authHeaders,
      body: jsonEncode({'is_active': !archived}),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Halı güncellenemedi.');
    }
    return Carpet.fromJson(data);
  }

  Future<List<PassportEntry>> getCarpetPassport(int carpetId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/carpets/$carpetId/passport?limit=100'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Halı geçmişi yüklenemedi.');
    }
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    return (data['history'] as List)
        .map((entry) => PassportEntry.fromJson(entry))
        .toList();
  }

  Future<MaintenanceReminder?> getReminder(int carpetId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/carpets/$carpetId/maintenance-reminder'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Hatırlatma bilgisi yüklenemedi.');
    }
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    return data == null ? null : MaintenanceReminder.fromJson(data);
  }

  Future<MaintenanceReminder> saveReminder(int carpetId, int months) async {
    final response = await _client.put(
      Uri.parse('$baseUrl/api/carpets/$carpetId/maintenance-reminder'),
      headers: _authHeaders,
      body: jsonEncode({'interval_months': months}),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = data['detail'];
      throw ApiException(
        detail is String ? detail : 'Hatırlatma kaydedilemedi.',
      );
    }
    return MaintenanceReminder.fromJson(data);
  }

  Future<void> pauseReminder(int carpetId) async {
    final response = await _client.delete(
      Uri.parse('$baseUrl/api/carpets/$carpetId/maintenance-reminder'),
      headers: _authHeaders,
    );
    if (response.statusCode != 204) {
      throw ApiException('Hatırlatma kapatılamadı.');
    }
  }

  Future<void> loadStainTypes() async {
    if (stainTypes.isNotEmpty) return;
    final response = await _client.get(
      Uri.parse('$baseUrl/api/evidence/stain-types'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Leke türleri yüklenemedi.');
    }
    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    stainTypes = data.map((item) => StainType.fromJson(item)).toList();
  }

  Future<CarpetEvidence> getEvidence(int orderItemId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/evidence/order-item/$orderItemId'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Kayıtlar yüklenemedi.');
    }
    return CarpetEvidence.fromJson(jsonDecode(utf8.decode(response.bodyBytes)));
  }

  Future<void> addDamage(int orderItemId, DamageDraft damage) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/evidence/order-item/$orderItemId/damages'),
      headers: _authHeaders,
      body: jsonEncode(damage.toJson()),
    );
    if (response.statusCode != 201) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'Hasar kaydedilemedi.');
    }
  }

  Future<void> uploadPhoto(
    int orderItemId,
    Uint8List bytes,
    String caption,
  ) async {
    final mimeType = imageMimeType(bytes);
    if (mimeType == null) {
      throw ApiException('Sadece JPEG, PNG veya WebP fotoğraf yüklenebilir.');
    }

    final request = http.MultipartRequest(
      'POST',
      Uri.parse('$baseUrl/api/evidence/order-item/$orderItemId/photos'),
    );
    request.headers.addAll(photoHeaders);
    request.fields['phase'] = 'customer';
    if (caption.isNotEmpty) request.fields['caption'] = caption;
    request.files.add(
      http.MultipartFile.fromBytes(
        'file',
        bytes,
        filename: 'hali.${mimeType.split('/').last}',
        contentType: MediaType.parse(mimeType),
      ),
    );

    final response = await http.Response.fromStream(
      await _client.send(request),
    );
    if (response.statusCode != 201) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'Fotoğraf yüklenemedi.');
    }
  }

  // kind is 'photo' or 'ai'
  Future<CarpetConsent> getCarpetConsent(int carpetId, String kind) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/evidence/carpet/$carpetId/$kind-consent'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('İzin metni yüklenemedi.');
    }
    return CarpetConsent.fromJson(jsonDecode(utf8.decode(response.bodyBytes)));
  }

  Future<void> grantCarpetConsent(
    int carpetId,
    String kind,
    String version,
  ) async {
    final response = await _client.put(
      Uri.parse('$baseUrl/api/evidence/carpet/$carpetId/$kind-consent'),
      headers: _authHeaders,
      body: jsonEncode({'decision': 'granted', 'consent_version': version}),
    );
    if (response.statusCode != 200) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'İzin kaydedilemedi.');
    }
  }

  Future<int> uploadCarpetPhoto(int carpetId, Uint8List bytes) async {
    final mimeType = imageMimeType(bytes);
    if (mimeType == null) {
      throw ApiException('Sadece JPEG, PNG veya WebP fotoğraf yüklenebilir.');
    }
    final request = http.MultipartRequest(
      'POST',
      Uri.parse('$baseUrl/api/evidence/carpet/$carpetId/photos'),
    );
    request.headers.addAll(photoHeaders);
    request.files.add(
      http.MultipartFile.fromBytes(
        'file',
        bytes,
        filename: 'hali.${mimeType.split('/').last}',
        contentType: MediaType.parse(mimeType),
      ),
    );
    final response = await http.Response.fromStream(
      await _client.send(request),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 201) {
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Fotoğraf yüklenemedi.');
    }
    return data['id'] as int;
  }

  Future<OrderPolicies> getPolicies(int orderId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/orders/$orderId/policies'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Hizmet koşulları yüklenemedi.');
    }
    return OrderPolicies.fromJson(jsonDecode(utf8.decode(response.bodyBytes)));
  }

  Future<void> acceptTerms(int orderId, String version) =>
      _putPolicy('/api/orders/$orderId/terms-acceptance', {'version': version});

  Future<void> setPhotoConsent(int orderId, String version, bool allowed) =>
      _putPolicy('/api/orders/$orderId/photo-consent', {
        'version': version,
        'decision': allowed ? 'granted' : 'withdrawn',
      });

  Future<void> setAiConsent(int orderId, String version, bool allowed) =>
      _putPolicy('/api/orders/$orderId/ai-consent', {
        'version': version,
        'decision': allowed ? 'granted' : 'withdrawn',
      });

  Future<void> _putPolicy(String path, Map<String, dynamic> body) async {
    final response = await _client.put(
      Uri.parse('$baseUrl$path'),
      headers: _authHeaders,
      body: jsonEncode(body),
    );
    if (response.statusCode != 204) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(
        detail is String ? detail : 'Seçiminiz kaydedilemedi.',
      );
    }
  }

  Future<void> cancelOrder(int orderId) async {
    final response = await _client.patch(
      Uri.parse('$baseUrl/api/orders/$orderId/cancel'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(
        detail is String ? detail : 'Sipariş iptal edilemedi.',
      );
    }
  }

  Future<void> rescheduleAppointment(int appointmentId, int slotId) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/appointments/$appointmentId/reschedule'),
      headers: _authHeaders,
      body: jsonEncode({'time_slot_id': slotId}),
    );
    if (response.statusCode != 201) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'Saat değiştirilemedi.');
    }
  }

  Future<DeliveryQr> getDeliveryQr(int orderItemId) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/order-items/$orderItemId/delivery-qr'),
      headers: _authHeaders,
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'QR kodu alınamadı.');
    }
    return DeliveryQr.fromJson(data);
  }

  Future<void> confirmReceipt(int orderId) async {
    final response = await _client.put(
      Uri.parse('$baseUrl/api/orders/$orderId/receipt'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'Teslim onaylanamadı.');
    }
  }

  Future<List<Review>> getReviews(int vendorId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendors/$vendorId/reviews?limit=100'),
    );
    if (response.statusCode != 200) {
      throw ApiException('Değerlendirmeler yüklenemedi.');
    }
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    return (data['items'] as List)
        .map((item) => Review.fromJson(item))
        .toList();
  }

  Future<void> addReview(int orderId, ReviewDraft review) => _postFeedback(
    '/api/orders/$orderId/review',
    review.toJson(),
    'Değerlendirme kaydedilemedi.',
  );

  Future<void> uploadReviewPhoto(int orderId, Uint8List bytes) async {
    final mimeType = imageMimeType(bytes);
    if (mimeType == null) {
      throw ApiException('Sadece JPEG, PNG veya WebP fotoğraf yüklenebilir.');
    }
    final request = http.MultipartRequest(
      'POST',
      Uri.parse('$baseUrl/api/orders/$orderId/review/photos'),
    );
    request.headers.addAll(photoHeaders);
    request.files.add(
      http.MultipartFile.fromBytes(
        'file',
        bytes,
        filename: 'yorum.${mimeType.split('/').last}',
        contentType: MediaType.parse(mimeType),
      ),
    );
    final response = await http.Response.fromStream(
      await _client.send(request),
    );
    if (response.statusCode != 200 && response.statusCode != 201) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'Fotoğraf yüklenemedi.');
    }
  }

  String reviewPhotoUrl(int photoId) =>
      '$baseUrl/api/review-photos/$photoId/content';

  Future<void> addComplaint(int orderId, ComplaintDraft complaint) =>
      _postFeedback(
        '/api/orders/$orderId/complaints',
        complaint.toJson(),
        'Şikâyet kaydedilemedi.',
      );

  Future<void> _postFeedback(
    String path,
    Map<String, dynamic> body,
    String fallback,
  ) async {
    final response = await _client.post(
      Uri.parse('$baseUrl$path'),
      headers: _authHeaders,
      body: jsonEncode(body),
    );
    if (response.statusCode != 201) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : fallback);
    }
  }

  Future<void> reportReview(int vendorId, int reviewId, String reason) =>
      _postFeedback('/api/vendors/$vendorId/reviews/$reviewId/reports', {
        'reason': reason,
      }, 'Bildirim gönderilemedi.');

  Future<List<Complaint>> getComplaints(int orderId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/orders/$orderId/complaints?limit=100'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Şikâyetler yüklenemedi.');
    }
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    return (data['items'] as List)
        .map((item) => Complaint.fromJson(item))
        .toList();
  }

  Future<List<AppNotification>> getNotifications({
    bool unreadOnly = false,
  }) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/notifications?limit=100&unread=$unreadOnly'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Bildirimler yüklenemedi.');
    }
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    return (data['items'] as List)
        .map((item) => AppNotification.fromJson(item))
        .toList();
  }

  Future<void> markNotificationRead(int notificationId) async {
    final response = await _client.put(
      Uri.parse('$baseUrl/api/notifications/$notificationId/read'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Bildirim güncellenemedi.');
    }
  }

  Future<AppUser> updateProfile({
    required String fullName,
    required String phoneNumber,
    required String? email,
  }) async {
    final response = await _client.patch(
      Uri.parse('$baseUrl/api/users/me'),
      headers: _authHeaders,
      body: jsonEncode({
        'full_name': fullName,
        'phone_number': phoneNumber,
        'email': email,
      }),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = data['detail'];
      throw ApiException(
        detail is String ? detail : 'Bilgileriniz kaydedilemedi.',
      );
    }
    currentUser = AppUser.fromJson(data);
    return currentUser!;
  }

  Future<void> changePassword(String current, String newPassword) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/users/me/password'),
      headers: _authHeaders,
      body: jsonEncode({
        'current_password': current,
        'new_password': newPassword,
      }),
    );
    if (response.statusCode != 204) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'Şifre değiştirilemedi.');
    }
  }

  Future<List<VendorResult>> searchVendors(Map<String, String> query) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendors/search').replace(queryParameters: query),
    );
    if (response.statusCode != 200) {
      throw ApiException('Firmalar aranamadı.');
    }
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    return (data['items'] as List)
        .map((item) => VendorResult.fromJson(item))
        .toList();
  }

  Future<List<Address>> getAddresses() async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/addresses?limit=100'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Adresler yüklenemedi.');
    }
    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => Address.fromJson(item)).toList();
  }

  Future<Address> saveAddress(Map<String, dynamic> body, {int? id}) async {
    final json = jsonEncode(body);
    final response = id == null
        ? await _client.post(
            Uri.parse('$baseUrl/api/addresses'),
            headers: _authHeaders,
            body: json,
          )
        : await _client.patch(
            Uri.parse('$baseUrl/api/addresses/$id'),
            headers: _authHeaders,
            body: json,
          );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != (id == null ? 201 : 200)) {
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Adres kaydedilemedi.');
    }
    return Address.fromJson(data);
  }

  Future<void> deleteAddress(int id) async {
    final response = await _client.delete(
      Uri.parse('$baseUrl/api/addresses/$id'),
      headers: _authHeaders,
    );
    if (response.statusCode != 204) throw ApiException('Adres silinemedi.');
  }

  Future<void> linkPhoto(int photoId, Observation observation) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/evidence/photos/$photoId/links'),
      headers: _authHeaders,
      body: jsonEncode({
        observation.isStain ? 'stain_id' : 'damage_id': observation.id,
      }),
    );
    if (response.statusCode != 201) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'Fotoğraf bağlanamadı.');
    }
  }

  Future<Map<int, CarpetEvidence>> getQuoteEvidence(int quoteId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/evidence/quote/$quoteId'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Kanıtlar yüklenemedi.');
    }
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    return {
      for (final item in data['items'] as List)
        item['order_item_id'] as int: CarpetEvidence.fromJson(item),
    };
  }

  Future<AiAnalysis> analyzePhoto(int photoId) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/evidence/photos/$photoId/analyses'),
      headers: _authHeaders,
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200 && response.statusCode != 201) {
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Analiz yapılamadı.');
    }
    return AiAnalysis.fromJson(data);
  }

  Future<Carpet> applyAnalysisToCarpet(
    int photoId,
    int analysisId, {
    int? carpetTypeId,
    String? texture,
    bool? hasStains,
  }) async {
    final response = await _client.put(
      Uri.parse(
        '$baseUrl/api/evidence/photos/$photoId/analyses/$analysisId/carpet-profile',
      ),
      headers: _authHeaders,
      body: jsonEncode({
        'carpet_type_id': ?carpetTypeId,
        'texture': ?texture,
        'has_stains': ?hasStains,
      }),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = data['detail'];
      throw ApiException(
        detail is String ? detail : 'Halı kartı güncellenemedi.',
      );
    }
    return Carpet.fromJson(data);
  }

  Future<List<StatusChange>> getOrderHistory(int orderId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/orders/$orderId/history?limit=100'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Sipariş geçmişi yüklenemedi.');
    }
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    return (data['items'] as List)
        .map((item) => StatusChange.fromJson(item))
        .toList();
  }

  Future<List<VendorResult>> recommendVendors(
    int districtId,
    int? carpetTypeId,
  ) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendors/recommendations').replace(
        queryParameters: {
          'district_id': '$districtId',
          'carpet_type_id': ?carpetTypeId?.toString(),
        },
      ),
    );
    if (response.statusCode != 200) {
      throw ApiException('Öneriler yüklenemedi.');
    }
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    return (data['items'] as List)
        .map((item) => VendorResult.fromJson(item))
        .toList();
  }

  Future<PlatformSettings> getPlatformSettings() async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/platform/settings'),
    );
    if (response.statusCode != 200) {
      throw ApiException('Platform ayarları yüklenemedi.');
    }
    return PlatformSettings.fromJson(
      jsonDecode(utf8.decode(response.bodyBytes)),
    );
  }

  Future<VendorComparison> compareVendors(
    List<int> vendorIds,
    int districtId,
    int carpetTypeId,
    double area,
  ) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendors/compare').replace(
        queryParameters: {
          'vendor_ids': [for (final id in vendorIds) '$id'],
          'district_id': '$districtId',
          'carpet_type_id': '$carpetTypeId',
          'area_sqm': '$area',
        },
      ),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = data['detail'];
      throw ApiException(
        detail is String ? detail : 'Firmalar karşılaştırılamadı.',
      );
    }
    return VendorComparison.fromJson(data);
  }

  Future<List<Campaign>> getCampaigns(int vendorId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendors/$vendorId/campaigns/active'),
    );
    if (response.statusCode != 200) {
      throw ApiException('Kampanyalar yüklenemedi.');
    }
    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data
        .where((item) => item['campaign_type'] == 'discount')
        .map((item) => Campaign.fromJson(item))
        .toList();
  }

  Future<CampaignPreview> previewCampaign(
    int orderId,
    CampaignChoice choice,
  ) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/orders/$orderId/campaign-preview'),
      headers: _authHeaders,
      body: jsonEncode(choice.toJson()),
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = data['detail'];
      throw ApiException(detail is String ? detail : 'Kampanya kodu geçersiz.');
    }
    return CampaignPreview.fromJson(data);
  }

  Future<void> payDemo(int orderId, String outcome, String key) async {
    final response = await _client.post(
      Uri.parse('$baseUrl/api/orders/$orderId/payment/demo'),
      headers: _authHeaders,
      body: jsonEncode({'outcome': outcome, 'idempotency_key': key}),
    );
    if (response.statusCode != 200) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'Ödeme yapılamadı.');
    }
  }

  Future<Payment?> getPayment(int orderId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/orders/$orderId/payment'),
      headers: _authHeaders,
    );
    if (response.statusCode == 404) return null;
    if (response.statusCode != 200) {
      throw ApiException('Ödeme bilgisi yüklenemedi.');
    }
    return Payment.fromJson(jsonDecode(utf8.decode(response.bodyBytes)));
  }

  Future<ReorderDraft> getReorderDraft(int orderId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/orders/$orderId/reorder'),
      headers: _authHeaders,
    );
    final data = jsonDecode(utf8.decode(response.bodyBytes));
    if (response.statusCode != 200) {
      final detail = data['detail'];
      throw ApiException(
        detail is String ? detail : 'Sipariş tekrar hazırlanamadı.',
      );
    }
    return ReorderDraft.fromJson(data);
  }

  Future<Vendor> getVendor(int vendorId) async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/vendors/$vendorId'),
    );
    if (response.statusCode != 200) {
      throw ApiException('Firma bilgisi yüklenemedi.');
    }
    return Vendor.fromJson(jsonDecode(utf8.decode(response.bodyBytes)));
  }

  Future<Map<String, bool>> getNotificationChannels() async {
    final response = await _client.get(
      Uri.parse('$baseUrl/api/notifications/channels'),
      headers: _authHeaders,
    );
    if (response.statusCode != 200) {
      throw ApiException('Bildirim ayarları yüklenemedi.');
    }
    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return {
      for (final item in data)
        item['channel'] as String: item['enabled'] as bool,
    };
  }

  Future<void> setNotificationChannel(String channel, bool enabled) async {
    final response = await _client.put(
      Uri.parse('$baseUrl/api/notifications/channels/$channel'),
      headers: _authHeaders,
      body: jsonEncode({'enabled': enabled}),
    );
    if (response.statusCode != 200) {
      final detail = jsonDecode(utf8.decode(response.bodyBytes))['detail'];
      throw ApiException(detail is String ? detail : 'Ayar kaydedilemedi.');
    }
  }
}
