import 'package:flutter_test/flutter_test.dart';
import 'package:roadresq_mobile/models/domain_models.dart';

void main() {
  test('NotificationModel deserializes from backend API payload', () {
    final n = NotificationModel.fromJson({
      'id': 1,
      'user_id': 2,
      'event_type': 'PROVIDER_ACCEPTED',
      'title': 'Provider Accepted Request',
      'message': 'Indiranagar Auto Aid accepted your request.',
      'entity_type': 'BreakdownRequest',
      'entity_id': 10,
      'is_read': false,
      'created_at': '2026-12-05T14:00:00+00:00',
    });

    expect(n.eventType, 'PROVIDER_ACCEPTED');
    expect(n.isRead, isFalse);
  });
}
