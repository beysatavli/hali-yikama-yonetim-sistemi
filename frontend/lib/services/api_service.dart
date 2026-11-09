import 'dart:convert';

import 'package:http/http.dart' as http;

import '../models/user.dart';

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
}
