import 'package:dio/dio.dart';

class ApiException implements Exception {
  final String code;
  final String message;
  final int? statusCode;
  final Map<String, dynamic> fields;

  const ApiException({
    required this.code,
    required this.message,
    this.statusCode,
    this.fields = const {},
  });

  factory ApiException.fromDioException(DioException err) {
    final response = err.response;
    final data = response?.data;
    if (data is Map<String, dynamic> && data['error'] is Map<String, dynamic>) {
      final errorObj = data['error'] as Map<String, dynamic>;
      return ApiException(
        code: (errorObj['code'] ?? 'API_ERROR').toString(),
        message: (errorObj['message'] ?? 'Request failed.').toString(),
        statusCode: response?.statusCode,
        fields: (errorObj['fields'] as Map<String, dynamic>?) ?? const {},
      );
    }
    if (err.type == DioExceptionType.connectionTimeout ||
        err.type == DioExceptionType.receiveTimeout ||
        err.type == DioExceptionType.connectionError) {
      return const ApiException(
        code: 'NETWORK_ERROR',
        message: 'Unable to reach RoadResQ server. Check your connection and retry.',
      );
    }
    return ApiException(
      code: 'HTTP_ERROR',
      message: err.message ?? 'Unexpected network error.',
      statusCode: response?.statusCode,
    );
  }

  @override
  String toString() => 'ApiException($code, $statusCode): $message';
}
