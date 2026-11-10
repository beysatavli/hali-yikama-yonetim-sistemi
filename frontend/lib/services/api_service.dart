import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/user.dart';
import '../models/vendor.dart';
import '../models/price.dart';

class ApiException implements Exception {
  final String message;

  ApiException(this.message);
}

class ApiService {
  static const String baseUrl = 'http://localhost:8000';

  String? token;

  Future<AppUser> login(String phoneNumber, String password) async {
    final response = await http.post(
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
    return user;
  }

  Future<List<Vendor>> getVendors() async {
    //means "later i will give you a list of firms"
    final response = await http.get(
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
    final response = await http.get(Uri.parse('$baseUrl/api/carpet-types/'));

    if (response.statusCode != 200) {
      throw ApiException('Hali turleri yuklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => CarpetType.fromJson(item)).toList();
  }

  Future<List<VendorPrice>> getVendorPrices(int vendorId) async {
    final response = await http.get(
      Uri.parse('$baseUrl/api/vendor-services/$vendorId'),
    );

    if (response.statusCode != 200) {
      throw ApiException('Fiyatlar yuklenemedi.');
    }

    final List data = jsonDecode(utf8.decode(response.bodyBytes));
    return data.map((item) => VendorPrice.fromJson(item)).toList();
  }
}
