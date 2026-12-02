import 'package:http/http.dart' as http;

// gives every request a time limit, so the app never waits forever
class TimeoutClient extends http.BaseClient {
  final http.Client _inner;
  final Duration limit;

  TimeoutClient(this._inner, {this.limit = const Duration(seconds: 15)});

  @override
  Future<http.StreamedResponse> send(http.BaseRequest request) {
    return _inner.send(request).timeout(limitFor(request));
  }

  Duration limitFor(http.BaseRequest request) {
    // photo uploads and AI analysis really can take long
    if (request is http.MultipartRequest ||
        request.url.path.endsWith('/analyses')) {
      return limit * 6;
    }
    // saving gets more time than reading
    return request.method == 'GET' ? limit : limit * 2;
  }
}
