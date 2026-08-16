import 'package:dio/dio.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../constants/app_constants.dart';

class ApiClient {
  static ApiClient? _instance;
  late final Dio _dio;
  final _storage = const FlutterSecureStorage();

  ApiClient._() {
    _dio = Dio(BaseOptions(
      baseUrl: AppConstants.apiBaseUrl,
      connectTimeout: AppConstants.apiTimeout,
      receiveTimeout: AppConstants.apiTimeout,
      headers: {'Content-Type': 'application/json'},
    ));

    _dio.interceptors.add(InterceptorsWrapper(
      onRequest: (options, handler) async {
        final token = await _storage.read(key: AppConstants.keyAccessToken);
        if (token != null) {
          options.headers['Authorization'] = 'Bearer $token';
        }
        final anonymous = await _storage.read(key: AppConstants.keyAnonymousMode);
        if (anonymous == 'true') {
          options.headers['X-Anonymous'] = 'true';
        }
        return handler.next(options);
      },
      onError: (error, handler) async {
        if (error.response?.statusCode == 401) {
          // Try to refresh token
          final refreshed = await _refreshToken();
          if (refreshed) {
            return handler.resolve(await _retry(error.requestOptions));
          }
        }
        return handler.next(error);
      },
    ));
  }

  static ApiClient get instance {
    _instance ??= ApiClient._();
    return _instance!;
  }

  Dio get dio => _dio;

  Future<bool> _refreshToken() async {
    try {
      final refreshToken = await _storage.read(key: AppConstants.keyRefreshToken);
      if (refreshToken == null) return false;

      final response = await _dio.post('/auth/refresh', data: {'refresh_token': refreshToken});
      final accessToken = response.data['access_token'] as String;
      await _storage.write(key: AppConstants.keyAccessToken, value: accessToken);
      return true;
    } catch (_) {
      return false;
    }
  }

  Future<Response> _retry(RequestOptions requestOptions) async {
    final token = await _storage.read(key: AppConstants.keyAccessToken);
    requestOptions.headers['Authorization'] = 'Bearer $token';
    return _dio.fetch(requestOptions);
  }

  // ── Auth ─────────────────────────────────────────────────────────────────

  Future<Map<String, dynamic>> login(String email, String password) async {
    final response = await _dio.post('/auth/login', data: {
      'email': email,
      'password': password,
    });
    return response.data as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> register(String email, String password, String fullName) async {
    final response = await _dio.post('/auth/register', data: {
      'email': email,
      'password': password,
      'full_name': fullName,
    });
    return response.data as Map<String, dynamic>;
  }

  // ── Search ────────────────────────────────────────────────────────────────

  Future<Map<String, dynamic>> search({
    required String query,
    String language = 'en',
    String? category,
    String searchType = 'hybrid',
    int topK = 10,
  }) async {
    final response = await _dio.post('/search/', data: {
      'query': query,
      'language': language,
      if (category != null) 'category': category,
      'search_type': searchType,
      'top_k': topK,
    });
    return response.data as Map<String, dynamic>;
  }

  // ── Q&A ───────────────────────────────────────────────────────────────────

  Future<Map<String, dynamic>> askQuestion({
    required String question,
    String language = 'en',
    bool anonymous = false,
    List<Map<String, String>> conversationHistory = const [],
  }) async {
    final response = await _dio.post('/qa/ask', data: {
      'question': question,
      'language': language,
      'anonymous': anonymous,
      'conversation_history': conversationHistory,
    });
    return response.data as Map<String, dynamic>;
  }

  // ── Documents ─────────────────────────────────────────────────────────────

  Future<List<dynamic>> getDocumentTypes() async {
    final response = await _dio.get('/documents/types');
    return response.data as List<dynamic>;
  }

  Future<Map<String, dynamic>> generateDocument({
    required String documentType,
    required Map<String, dynamic> variables,
    String language = 'en',
  }) async {
    final response = await _dio.post('/documents/generate', data: {
      'document_type': documentType,
      'variables': variables,
      'language': language,
    });
    return response.data as Map<String, dynamic>;
  }

  // ── Procedures ────────────────────────────────────────────────────────────

  Future<Map<String, dynamic>> getProcedures() async {
    final response = await _dio.get('/procedures/');
    return response.data as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> getProcedure(String actionType) async {
    final response = await _dio.get('/procedures/$actionType');
    return response.data as Map<String, dynamic>;
  }

  // ── Citations ─────────────────────────────────────────────────────────────

  Future<Map<String, dynamic>> getStatuteCitationGraph(int statuteId) async {
    final response = await _dio.get('/citations/statute/$statuteId/graph');
    return response.data as Map<String, dynamic>;
  }

  Future<Map<String, dynamic>> getJudgmentSummary(int judgmentId) async {
    final response = await _dio.get('/citations/judgment/$judgmentId');
    return response.data as Map<String, dynamic>;
  }

  // ── Translation ───────────────────────────────────────────────────────────

  Future<String> translate(String text, String sourceLang, String targetLang) async {
    final response = await _dio.post('/translate/', data: {
      'text': text,
      'source_lang': sourceLang,
      'target_lang': targetLang,
    });
    return (response.data as Map<String, dynamic>)['translated'] as String;
  }
}
