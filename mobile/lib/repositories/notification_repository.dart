import '../core/network/api_client.dart';
import '../models/domain_models.dart';

class NotificationRepository {
  final ApiClient _client;

  const NotificationRepository(this._client);

  Future<List<NotificationModel>> listNotifications() async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/notifications');
      final items = (resp.data?['items'] as List<dynamic>? ?? []);
      return items
          .map((e) => NotificationModel.fromJson(e as Map<String, dynamic>))
          .toList();
    });
  }

  Future<int> getUnreadCount() async {
    return _client.guard(() async {
      final resp = await _client.dio.get<Map<String, dynamic>>('/notifications/unread-count');
      return (resp.data?['unread_count'] as num?)?.toInt() ?? 0;
    });
  }

  Future<void> markRead(int id) async {
    await _client.guard(() => _client.dio.post('/notifications/$id/read'));
  }

  Future<void> markAllRead() async {
    await _client.guard(() => _client.dio.post('/notifications/read-all'));
  }
}
