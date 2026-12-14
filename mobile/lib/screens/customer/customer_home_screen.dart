import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../models/auth_models.dart';
import '../../models/domain_models.dart';
import '../../providers/app_providers.dart';
import '../../widgets/safety_notice_card.dart';
import '../../widgets/shared_states.dart';
import '../../widgets/status_badge.dart';

class CustomerHomeScreen extends ConsumerStatefulWidget {
  final UserModel user;

  const CustomerHomeScreen({super.key, required this.user});

  @override
  ConsumerState<CustomerHomeScreen> createState() => _CustomerHomeScreenState();
}

class _CustomerHomeScreenState extends ConsumerState<CustomerHomeScreen>
    with WidgetsBindingObserver {
  bool _loading = true;
  String? _error;
  List<BreakdownRequestModel> _requests = const [];
  DateTime? _lastUpdated;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _load();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _load();
    }
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await ref.read(customerRepositoryProvider).listRequests();
      if (mounted) {
        setState(() {
          _requests = list;
          _lastUpdated = DateTime.now();
          _loading = false;
        });
      }
    } on ApiException catch (e) {
      if (mounted) {
        setState(() {
          _error = e.message;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) {
        setState(() {
          _error = 'Unable to load requests. Tap retry.';
          _loading = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('RoadResQ • ${widget.user.name}'),
        actions: [
          IconButton(
            tooltip: 'Notifications',
            icon: const Icon(Icons.notifications_outlined),
            onPressed: () => context.push('/notifications'),
          ),
          IconButton(
            tooltip: 'My Vehicles',
            icon: const Icon(Icons.directions_car),
            onPressed: () => context.push('/customer/vehicles'),
          ),
          IconButton(
            tooltip: 'Sign Out',
            icon: const Icon(Icons.logout),
            onPressed: () => ref.read(authStateProvider.notifier).logout(),
          ),
        ],
      ),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            Container(
              padding: const EdgeInsets.all(18),
              decoration: BoxDecoration(
                gradient: const LinearGradient(
                  colors: [RoadResQColors.navy, RoadResQColors.darkNavySurface],
                  begin: Alignment.topLeft,
                  end: Alignment.bottomRight,
                ),
                borderRadius: BorderRadius.circular(16),
                border: Border.all(color: RoadResQColors.amber.withValues(alpha: 0.35)),
              ),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Calm in a Crisis',
                    style: Theme.of(context).textTheme.labelMedium?.copyWith(
                          color: RoadResQColors.amber,
                          fontWeight: FontWeight.w700,
                        ),
                  ),
                  const SizedBox(height: 4),
                  Text(
                    'Hello, ${widget.user.name}',
                    style: Theme.of(context).textTheme.titleLarge?.copyWith(
                          color: Colors.white,
                          fontWeight: FontWeight.w800,
                        ),
                  ),
                  const SizedBox(height: 6),
                  const Text(
                    'Report a vehicle breakdown and connect with verified local garages.',
                    style: TextStyle(color: Colors.white70, fontSize: 13),
                  ),
                  const SizedBox(height: 14),
                  ElevatedButton.icon(
                    onPressed: () => context.push('/customer/request/new').then((_) => _load()),
                    icon: const Icon(Icons.build_circle_outlined),
                    label: const Text('Request Assistance'),
                  ),
                ],
              ),
            ),
            const SizedBox(height: 12),
            const SafetyNoticeCard(),
            const SizedBox(height: 10),
            OutlinedButton.icon(
              onPressed: () => context.push('/customer/vehicles'),
              icon: const Icon(Icons.two_wheeler),
              label: const Text('Manage Vehicles'),
            ),
            const SizedBox(height: 20),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text('My Requests', style: Theme.of(context).textTheme.titleMedium),
                if (_lastUpdated != null)
                  Text(
                    'Updated ${_lastUpdated!.hour.toString().padLeft(2, '0')}:${_lastUpdated!.minute.toString().padLeft(2, '0')}',
                    style: Theme.of(context).textTheme.bodySmall,
                  ),
              ],
            ),
            const SizedBox(height: 8),
            if (_loading)
              const Padding(
                padding: EdgeInsets.all(24),
                child: Center(child: CircularProgressIndicator()),
              )
            else if (_error != null)
              ErrorRetryView(message: _error!, onRetry: _load)
            else if (_requests.isEmpty)
              EmptyStateView(
                icon: Icons.build_circle_outlined,
                title: 'No breakdown requests yet',
                message: 'Tap "Request Assistance" when you need roadside help.',
                actionLabel: 'Request Assistance',
                onAction: () => context.push('/customer/request/new').then((_) => _load()),
              )
            else
              ..._requests.map(
                (r) => Card(
                  margin: const EdgeInsets.only(bottom: 10),
                  child: ListTile(
                    title: Text(r.referenceNumber, style: const TextStyle(fontWeight: FontWeight.w600)),
                    subtitle: Text('${r.locality} (${r.pinCode})\n${r.description}', maxLines: 2, overflow: TextOverflow.ellipsis),
                    trailing: StatusBadge(status: r.status),
                    isThreeLine: true,
                    onTap: () => context.push('/customer/requests/${r.id}').then((_) => _load()),
                  ),
                ),
              ),
          ],
        ),
      ),
    );
  }
}
