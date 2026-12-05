import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:roadresq_mobile/core/network/api_exception.dart';

void main() {
  test('Network timeout and connection errors map to retryable ApiException', () {
    for (final type in [
      DioExceptionType.connectionTimeout,
      DioExceptionType.receiveTimeout,
      DioExceptionType.connectionError,
    ]) {
      final err = DioException(
        requestOptions: RequestOptions(path: '/requests'),
        type: type,
      );
      final mapped = ApiException.fromDioException(err);
      expect(mapped.code, 'NETWORK_ERROR');
      expect(mapped.message, contains('connection'));
    }
  });
}
