import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../core/network/api_exception.dart';
import '../models/domain_models.dart';
import '../providers/app_providers.dart';

class NotificationsScreen extends ConsumerStatefulWidget {
  const NotificationsScreen({super.key});

  @override
  ConsumerState<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends ConsumerState<NotificationsScreen> {
  bool _loading = true;
  String? _error;
  List<NotificationModel> _items = const [];

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await ref.read(notificationRepositoryProvider).listNotifications();
      if (mounted) setState(() => _items = list);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('Notifications'),
        actions: [
          if (_items.any((n) => !n.isRead))
            TextButton(
              onPressed: () async {
                await ref.read(notificationRepositoryProvider).markAllRead();
                await _load();
              },
              child: const Text('Mark All Read', style: TextStyle(color: Colors.white)),
            ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [Text(_error!), TextButton(onPressed: _load, child: const Text('Retry'))],
                  ),
                )
              : _items.isEmpty
                  ? const Center(child: Text('No notifications yet.'))
                  : RefreshIndicator(
                      onRefresh: _load,
                      child: ListView.builder(
                        padding: const EdgeInsets.all(16),
                        itemCount: _items.length,
                        itemBuilder: (_, i) {
                          final n = _items[i];
                          return Card(
                            child: ListTile(
                              leading: Icon(
                                n.isRead ? Icons.notifications_none : Icons.notifications_active,
                              ),
                              title: Text(
                                n.title,
                                style: TextStyle(
                                  fontWeight: n.isRead ? FontWeight.normal : FontWeight.bold,
                                ),
                              ),
                              subtitle: Text(n.message),
                              onTap: n.entityId == null
                                  ? null
                                  : () async {
                                      if (!n.isRead) {
                                        await ref.read(notificationRepositoryProvider).markRead(n.id);
                                      }
                                      final user = ref.read(authStateProvider).valueOrNull;
                                      if (!context.mounted || user == null) return;
                                      if (n.entityType == 'BreakdownRequest' || n.entityType == 'request') {
                                        if (user.role == 'CUSTOMER') {
                                          context.push('/customer/requests/${n.entityId}');
                                        } else if (user.role == 'PROVIDER') {
                                          context.push('/provider/requests/${n.entityId}');
                                        }
                                      }
                                    },
                              trailing: n.isRead
                                  ? null
                                  : IconButton(
                                      tooltip: 'Mark Read',
                                      icon: const Icon(Icons.done),
                                      onPressed: () async {
                                        await ref.read(notificationRepositoryProvider).markRead(n.id);
                                        await _load();
                                      },
                                    ),
                            ),
                          );
                        },
                      ),
                    ),
    );
  }
}
