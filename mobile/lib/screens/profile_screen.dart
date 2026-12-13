import 'package:file_picker/file_picker.dart';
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
  final _currentPasswordCtrl = TextEditingController();
  final _newPasswordCtrl = TextEditingController();
  final _confirmPasswordCtrl = TextEditingController();

  bool _loading = true;
  bool _saving = false;
  bool _uploadingDocument = false;
  bool _hasProviderProfile = false;
  String _selectedDocumentType = 'ID';
  List<Map<String, dynamic>> _providerDocuments = const [];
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
    _currentPasswordCtrl.dispose();
    _newPasswordCtrl.dispose();
    _confirmPasswordCtrl.dispose();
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

    if (user.role == 'PROVIDER') {
      setState(() {
        _loading = true;
        _error = null;
      });
      try {
        final repository = ref.read(providerRepositoryProvider);
        final profile = await repository.getMyProfile();
        final documents = profile == null ? <Map<String, dynamic>>[] : await repository.listMyDocuments();
        if (mounted) {
          setState(() {
            _hasProviderProfile = profile != null;
            _providerDocuments = documents;
            _loading = false;
          });
        }
      } on ApiException catch (error) {
        if (mounted) {
          setState(() {
            _error = error.message;
            _loading = false;
          });
        }
      } catch (_) {
        if (mounted) {
          setState(() {
            _error = 'Unable to load provider documents.';
            _loading = false;
          });
        }
      }
      return;
    }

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

  Future<void> _uploadProviderDocument() async {
    final selected = await FilePicker.platform.pickFiles(
      type: FileType.custom,
      allowedExtensions: const ['pdf', 'jpg', 'jpeg', 'png', 'webp'],
    );
    if (selected == null || selected.files.isEmpty) return;
    final file = selected.files.single;
    final path = file.path;
    if (path == null) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Unable to access the selected file. Choose another document.')),
      );
      return;
    }

    setState(() => _uploadingDocument = true);
    try {
      final repository = ref.read(providerRepositoryProvider);
      await repository.uploadDocument(
        documentType: _selectedDocumentType,
        filePath: path,
        fileName: file.name,
      );
      final documents = await repository.listMyDocuments();
      if (mounted) {
        setState(() => _providerDocuments = documents);
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('Document uploaded for verification.')),
        );
      }
    } on ApiException catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error.message)));
      }
    } finally {
      if (mounted) setState(() => _uploadingDocument = false);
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

  Future<void> _changePassword() async {
    if (_newPasswordCtrl.text.length < 8 ||
        _newPasswordCtrl.text != _confirmPasswordCtrl.text) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Use 8+ characters and make sure both new passwords match.')),
      );
      return;
    }
    setState(() => _saving = true);
    try {
      await ref.read(authRepositoryProvider).changePassword(
            currentPassword: _currentPasswordCtrl.text,
            newPassword: _newPasswordCtrl.text,
          );
      await ref.read(authStateProvider.notifier).logout();
    } on ApiException catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error.message)));
      }
    } finally {
      if (mounted) setState(() => _saving = false);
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
                    if (user?.role == 'PROVIDER') ...[
                      const SizedBox(height: 16),
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Verification Documents',
                                style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                              ),
                              const SizedBox(height: 6),
                              const Text(
                                'Upload an identity document, shop photo, or business licence (PDF or image, up to 10 MB).',
                              ),
                              if (!_hasProviderProfile) ...[
                                const SizedBox(height: 8),
                                const Text('Complete provider registration before uploading documents.'),
                              ] else ...[
                                const SizedBox(height: 12),
                                DropdownButtonFormField<String>(
                                  value: _selectedDocumentType,
                                  decoration: const InputDecoration(labelText: 'Document type'),
                                  items: const [
                                    DropdownMenuItem(value: 'ID', child: Text('Identity document')),
                                    DropdownMenuItem(value: 'SHOP_PHOTO', child: Text('Shop photo')),
                                    DropdownMenuItem(value: 'LICENSE', child: Text('Business licence')),
                                  ],
                                  onChanged: _uploadingDocument
                                      ? null
                                      : (value) {
                                          if (value != null) {
                                            setState(() => _selectedDocumentType = value);
                                          }
                                        },
                                ),
                                const SizedBox(height: 10),
                                OutlinedButton.icon(
                                  onPressed: _uploadingDocument ? null : _uploadProviderDocument,
                                  icon: _uploadingDocument
                                      ? const SizedBox(
                                          width: 18,
                                          height: 18,
                                          child: CircularProgressIndicator(strokeWidth: 2),
                                        )
                                      : const Icon(Icons.upload_file),
                                  label: Text(_uploadingDocument ? 'Uploading...' : 'Choose and upload file'),
                                ),
                                for (final document in _providerDocuments)
                                  ListTile(
                                    contentPadding: EdgeInsets.zero,
                                    title: Text((document['document_type'] ?? 'Document').toString().replaceAll('_', ' ')),
                                    subtitle: Text(
                                      '${document['original_filename'] ?? ''} • ${document['status'] ?? 'PENDING'}'
                                      '${document['review_note'] == null ? '' : '\n${document['review_note']}'}',
                                    ),
                                    isThreeLine: document['review_note'] != null,
                                  ),
                              ],
                            ],
                          ),
                        ),
                      ),
                    ],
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
                    if (user != null) ...[
                      const SizedBox(height: 16),
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                'Change Password',
                                style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _currentPasswordCtrl,
                                obscureText: true,
                                decoration: const InputDecoration(labelText: 'Current password'),
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _newPasswordCtrl,
                                obscureText: true,
                                decoration: const InputDecoration(labelText: 'New password (8+ characters)'),
                              ),
                              const SizedBox(height: 12),
                              TextField(
                                controller: _confirmPasswordCtrl,
                                obscureText: true,
                                decoration: const InputDecoration(labelText: 'Confirm new password'),
                              ),
                              const SizedBox(height: 16),
                              ElevatedButton(
                                onPressed: _saving ? null : _changePassword,
                                child: const Text('Change and sign out'),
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
