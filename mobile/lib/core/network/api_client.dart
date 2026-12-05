import 'dart:async';
import 'dart:convert';

import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';

import '../storage/token_storage.dart';
import 'api_exception.dart';

const String defaultApiBaseUrl = String.fromEnvironment(
  'API_BASE_URL',
  defaultValue: 'http://10.0.2.2:5000/api/v1',
);

class ApiClient {
  final Dio dio;
  final TokenStorage tokenStorage;
  final VoidCallback? onSessionExpired;

  Completer<String?>? _refreshCompleter;

  ApiClient({
    required this.tokenStorage,
    this.onSessionExpired,
    String baseUrl = defaultApiBaseUrl,
  }) : dio = Dio(
          BaseOptions(
            baseUrl: baseUrl,
            connectTimeout: const Duration(seconds: 15),
            receiveTimeout: const Duration(seconds: 15),
            headers: {'Accept': 'application/json'},
          ),
        ) {
    dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) async {
          final token = await tokenStorage.getAccessToken();
          if (token != null && token.isNotEmpty) {
            options.headers['Authorization'] = 'Bearer $token';
          }
          handler.next(options);
        },
        onError: (err, handler) async {
          final status = err.response?.statusCode;
          final path = err.requestOptions.path;
          final alreadyRetried = err.requestOptions.extra['_retried'] == true;

          if (status == 401 && !alreadyRetried && !path.startsWith('/auth/')) {
            final newToken = await _refreshAccessToken();
            if (newToken != null) {
              err.requestOptions.extra['_retried'] = true;
              err.requestOptions.headers['Authorization'] = 'Bearer $newToken';
              try {
                final retryResponse = await dio.fetch(err.requestOptions);
                return handler.resolve(retryResponse);
              } on DioException catch (retryErr) {
                return handler.next(retryErr);
              }
            }
          }
          handler.next(err);
        },
      ),
    );
  }

  /// Single-flight refresh so parallel 401s do not trigger refresh-token reuse.
  Future<String?> _refreshAccessToken() async {
    if (_refreshCompleter != null) {
      return _refreshCompleter!.future;
    }

    _refreshCompleter = Completer<String?>();
    try {
      final refreshToken = await tokenStorage.getRefreshToken();
      if (refreshToken == null || refreshToken.isEmpty) {
        await tokenStorage.clearAll();
        onSessionExpired?.call();
        _refreshCompleter!.complete(null);
        return null;
      }

      final refreshDio = Dio(BaseOptions(baseUrl: dio.options.baseUrl));
      final resp = await refreshDio.post<Map<String, dynamic>>(
        '/auth/refresh',
        data: {'refresh_token': refreshToken},
      );

      final data = resp.data ?? {};
      final newAccess = data['access_token'] as String?;
      final newRefresh = data['refresh_token'] as String?;
      final user = data['user'];

      if (newAccess == null || newRefresh == null) {
        await tokenStorage.clearAll();
        onSessionExpired?.call();
        _refreshCompleter!.complete(null);
        return null;
      }

      await tokenStorage.saveTokens(
        accessToken: newAccess,
        refreshToken: newRefresh,
        userJson: user != null ? jsonEncode(user) : null,
      );
      _refreshCompleter!.complete(newAccess);
      return newAccess;
    } catch (_) {
      await tokenStorage.clearAll();
      onSessionExpired?.call();
      _refreshCompleter!.complete(null);
      return null;
    } finally {
      _refreshCompleter = null;
    }
  }

  Future<T> guard<T>(Future<T> Function() fn) async {
    try {
      return await fn();
    } on DioException catch (err) {
      throw ApiException.fromDioException(err);
    }
  }
}
