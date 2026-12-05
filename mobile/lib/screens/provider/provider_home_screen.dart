import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';

import '../../core/network/api_exception.dart';
import '../../models/auth_models.dart';
import '../../providers/app_providers.dart';
import '../../widgets/status_badge.dart';

class ProviderHomeScreen extends ConsumerStatefulWidget {
  final UserModel user;

  const ProviderHomeScreen({super.key, required this.user});

  @override
  ConsumerState<ProviderHomeScreen> createState() => _ProviderHomeScreenState();
}

class _ProviderHomeScreenState extends ConsumerState<ProviderHomeScreen>
    with WidgetsBindingObserver {
  bool _loading = true;
  bool _busy = false;
  String? _error;
  Map<String, dynamic>? _profile;
  final _nameCtrl = TextEditingController();
  final _addrCtrl = TextEditingController();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _load();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _nameCtrl.dispose();
    _addrCtrl.dispose();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final prof = await ref.read(providerRepositoryProvider).getMyProfile();
      if (mounted) {
        setState(() {
          _profile = prof;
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
    }
  }

  Future<void> _toggleAvailability(String status) async {
    setState(() => _busy = true);
    try {
      final updated = await ref.read(providerRepositoryProvider).setAvailability(status);
      if (mounted) setState(() => _profile = updated);
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _submitProfile() async {
    if (_nameCtrl.text.trim().length < 2 || _addrCtrl.text.trim().length < 5) return;
    setState(() => _busy = true);
    try {
      final created = await ref.read(providerRepositoryProvider).registerProfile(
            businessName: _nameCtrl.text,
            address: _addrCtrl.text,
          );
      if (mounted) setState(() => _profile = created);
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
      }
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(
        title: Text('Provider • ${widget.user.name}'),
        actions: [
          IconButton(
            tooltip: 'Notifications',
            icon: const Icon(Icons.notifications_outlined),
            onPressed: () => context.push('/notifications'),
          ),
          IconButton(
            tooltip: 'Sign Out',
            icon: const Icon(Icons.logout),
            onPressed: () => ref.read(authStateProvider.notifier).logout(),
          ),
        ],
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      Text(_error!),
                      TextButton(onPressed: _load, child: const Text('Retry')),
                    ],
                  ),
                )
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      if (_profile == null) ...[
                        Card(
                          child: Padding(
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.stretch,
                              children: [
                                Text('Submit Provider Profile', style: Theme.of(context).textTheme.titleMedium),
                                const SizedBox(height: 12),
                                TextField(controller: _nameCtrl, decoration: const InputDecoration(labelText: 'Business Name')),
                                const SizedBox(height: 10),
                                TextField(controller: _addrCtrl, decoration: const InputDecoration(labelText: 'Workshop Address')),
                                const SizedBox(height: 14),
                                ElevatedButton(
                                  onPressed: _busy ? null : _submitProfile,
                                  child: const Text('Submit for Verification'),
                                ),
                              ],
                            ),
                          ),
                        ),
                      ] else ...[
                        Card(
                          child: Padding(
                            padding: const EdgeInsets.all(16),
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(_profile!['business_name'] as String, style: Theme.of(context).textTheme.titleLarge),
                                const SizedBox(height: 8),
                                Wrap(
                                  spacing: 8,
                                  runSpacing: 8,
                                  children: [
                                    StatusBadge(status: _profile!['verification_status'] as String),
                                    StatusBadge(status: _profile!['availability_status'] as String),
                                  ],
                                ),
                                const SizedBox(height: 8),
                                Text('Active Jobs: ${_profile!['active_job_count']} / ${_profile!['max_active_jobs']}'),
                                if (_profile!['verification_status'] == 'APPROVED') ...[
                                  const SizedBox(height: 12),
                                  Row(
                                    children: [
                                      Expanded(
                                        child: ElevatedButton(
                                          onPressed: _busy ? null : () => _toggleAvailability('AVAILABLE'),
                                          child: const Text('Set Available'),
                                        ),
                                      ),
                                      const SizedBox(width: 8),
                                      Expanded(
                                        child: OutlinedButton(
                                          onPressed: _busy ? null : () => _toggleAvailability('OFFLINE'),
                                          child: const Text('Set Offline'),
                                        ),
                                      ),
                                    ],
                                  ),
                                ],
                              ],
                            ),
                          ),
                        ),
                        const SizedBox(height: 16),
                        ElevatedButton.icon(
                          onPressed: () => context.push('/provider/requests').then((_) => _load()),
                          icon: const Icon(Icons.assignment_outlined),
                          label: const Text('Incoming & Active Requests'),
                        ),
                        const SizedBox(height: 10),
                        OutlinedButton.icon(
                          onPressed: () => context.push('/provider/services'),
                          icon: const Icon(Icons.settings_outlined),
                          label: const Text('Manage Services & PIN Areas'),
                        ),
                      ],
                    ],
                  ),
                ),
    );
  }
}
