import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../core/network/api_exception.dart';
import '../models/auth_models.dart';
import '../providers/app_providers.dart';
import '../widgets/shared_states.dart';

class ProfileScreen extends ConsumerStatefulWidget {
  final UserModel? user;

  const ProfileScreen({super.key, this.user});

  @override
  ConsumerState<ProfileScreen> createState() => _ProfileScreenState();
}

class _ProfileScreenState extends ConsumerState<ProfileScreen> {
  final _nameCtrl = TextEditingController();
  final _phoneCtrl = TextEditingController();
  final _areaCtrl = TextEditingController();
  final _emergencyCtrl = TextEditingController();

  bool _loading = true;
  bool _saving = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _nameCtrl.dispose();
    _phoneCtrl.dispose();
    _areaCtrl.dispose();
    _emergencyCtrl.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    final user = widget.user ?? ref.read(authStateProvider).valueOrNull;
    if (user == null) {
      setState(() {
        _loading = false;
      });
      return;
    }
    _nameCtrl.text = user.name;
    _phoneCtrl.text = user.phone;

    if (user.role != 'CUSTOMER') {
      setState(() {
        _loading = false;
        _error = null;
      });
      return;
    }

    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final data = await ref.read(customerRepositoryProvider).getMyProfile();
      final userMap = data['user'] as Map<String, dynamic>?;
      if (userMap != null) {
        _nameCtrl.text = (userMap['name'] ?? user.name).toString();
        _phoneCtrl.text = (userMap['phone'] ?? user.phone).toString();
      }
      _areaCtrl.text = (data['preferred_area'] ?? '').toString();
      _emergencyCtrl.text = (data['emergency_contact'] ?? '').toString();
      if (mounted) {
        setState(() => _loading = false);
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
          _error = 'Unable to load profile.';
          _loading = false;
        });
      }
    }
  }

  Future<void> _save() async {
    setState(() => _saving = true);
    try {
      await ref.read(customerRepositoryProvider).updateMyProfile(
            name: _nameCtrl.text,
            phone: _phoneCtrl.text,
            preferredArea: _areaCtrl.text,
            emergencyContact: _emergencyCtrl.text,
          );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Profile updated.')),
        );
      }
    } on ApiException catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text(e.message)),
        );
      }
    } finally {
      if (mounted) setState(() => _saving = false);
    }
  }

  Future<void> _confirmSignOut() async {
    final confirmed = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Sign out?'),
        content: const Text('You will need to sign in again to manage requests.'),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Cancel')),
          ElevatedButton(onPressed: () => Navigator.of(ctx).pop(true), child: const Text('Sign Out')),
        ],
      ),
    );
    if (confirmed == true) {
      await ref.read(authStateProvider.notifier).logout();
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = widget.user ?? ref.watch(authStateProvider).valueOrNull;
    final themeMode = ref.watch(themeModeProvider);

    return Scaffold(
      appBar: AppBar(title: const Text('Profile & Settings')),
      body: _loading
          ? const Padding(
              padding: EdgeInsets.all(16),
              child: Column(children: [SkeletonCard(), SkeletonCard()]),
            )
          : _error != null
              ? ErrorRetryView(message: _error!, onRetry: _load)
              : ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    if (user != null)
                      Card(
                        child: ListTile(
                          leading: CircleAvatar(
                            child: Text(user.name.isNotEmpty ? user.name[0].toUpperCase() : 'R'),
                          ),
                          title: Text(user.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                          subtitle: Text('${user.email}\nRole: ${user.role}'),
                          isThreeLine: true,
                        ),
                      ),
                    const SizedBox(height: 16),
                    Card(
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text(
                              'Appearance',
                              style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                            ),
                            const SizedBox(height: 10),
                            SegmentedButton<ThemeMode>(
                              segments: const [
                                ButtonSegment(value: ThemeMode.system, label: Text('System'), icon: Icon(Icons.brightness_auto)),
                                ButtonSegment(value: ThemeMode.light, label: Text('Light'), icon: Icon(Icons.light_mode_outlined)),
                                ButtonSegment(value: ThemeMode.dark, label: Text('Dark'), icon: Icon(Icons.dark_mode_outlined)),
                              ],
                              selected: {themeMode},
                              onSelectionChanged: (sel) {
                                ref.read(themeModeProvider.notifier).state = sel.first;
                              },
                            ),
                          ],
                        ),
                      ),
                    ),
                    if (user?.role == 'CUSTOMER') ...[
                      const SizedBox(height: 16),
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Customer Details',
                                style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _nameCtrl,
                                decoration: const InputDecoration(labelText: 'Full Name'),
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _phoneCtrl,
                                keyboardType: TextInputType.phone,
                                decoration: const InputDecoration(labelText: 'Phone Number'),
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _areaCtrl,
                                decoration: const InputDecoration(labelText: 'Preferred Area (e.g. Koramangala)'),
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _emergencyCtrl,
                                keyboardType: TextInputType.phone,
                                decoration: const InputDecoration(
                                  labelText: 'Emergency Contact (optional)',
                                  helperText: 'Trusted contact number for roadside coordination',
                                ),
                              ),
                              const SizedBox(height: 16),
                              ElevatedButton(
                                onPressed: _saving ? null : _save,
                                child: Text(_saving ? 'Saving...' : 'Save Profile'),
                              ),
                            ],
                          ),
                        ),
                      ),
                    ],
                    const SizedBox(height: 20),
                    OutlinedButton.icon(
                      onPressed: _confirmSignOut,
                      icon: const Icon(Icons.logout),
                      label: const Text('Sign Out'),
                    ),
                  ],
                ),
    );
  }
}
