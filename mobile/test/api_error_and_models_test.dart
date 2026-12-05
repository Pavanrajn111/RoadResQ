import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:roadresq_mobile/core/network/api_exception.dart';
import 'package:roadresq_mobile/models/auth_models.dart';
import 'package:roadresq_mobile/models/domain_models.dart';
import 'package:roadresq_mobile/widgets/safety_notice_card.dart';

void main() {
  test('ApiException parses standard backend error envelope', () {
    final dioErr = DioException(
      requestOptions: RequestOptions(path: '/requests'),
      response: Response(
        requestOptions: RequestOptions(path: '/requests'),
        statusCode: 422,
        data: {
          'error': {
            'code': 'VALIDATION_ERROR',
            'message': 'Validation failed.',
            'fields': {
              'pin_code': ['Must be 6 digits'],
            },
          },
        },
      ),
      type: DioExceptionType.badResponse,
    );

    final parsed = ApiException.fromDioException(dioErr);
    expect(parsed.code, 'VALIDATION_ERROR');
    expect(parsed.statusCode, 422);
    expect(parsed.fields['pin_code'], ['Must be 6 digits']);
  });

  test('OpenAPI-aligned UserModel and BreakdownRequestModel deserialize', () {
    final user = UserModel.fromJson({
      'id': 1,
      'name': 'Asha Rao',
      'email': 'asha@example.com',
      'phone': '9876543210',
      'role': 'CUSTOMER',
      'account_status': 'ACTIVE',
    });
    expect(user.role, 'CUSTOMER');

    final req = BreakdownRequestModel.fromJson({
      'id': 10,
      'reference_number': 'RRQ-20261205-ABC123',
      'customer_id': 1,
      'vehicle_id': 2,
      'category_id': 3,
      'pin_code': '560038',
      'locality': 'Indiranagar',
      'landmark': 'Metro Station',
      'description': 'Flat tyre',
      'has_photo': false,
      'status': 'PENDING',
    });
    expect(req.isTerminal, isFalse);
    expect(req.referenceNumber, 'RRQ-20261205-ABC123');
  });

  testWidgets('SafetyNoticeCard displays non-emergency disclaimer', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(body: SafetyNoticeCard()),
      ),
    );
    expect(find.textContaining('NOT an emergency service'), findsOneWidget);
  });
}
