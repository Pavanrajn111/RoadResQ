import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:uuid/uuid.dart';

import '../../core/network/api_exception.dart';
import '../../models/domain_models.dart';
import '../../providers/app_providers.dart';

class BreakdownWizardScreen extends ConsumerStatefulWidget {
  const BreakdownWizardScreen({super.key});

  @override
  ConsumerState<BreakdownWizardScreen> createState() => _BreakdownWizardScreenState();
}

class _BreakdownWizardScreenState extends ConsumerState<BreakdownWizardScreen> {
  final _formKey = GlobalKey<FormState>();
  final _pinCtrl = TextEditingController();
  final _localityCtrl = TextEditingController();
  final _landmarkCtrl = TextEditingController();
  final _descCtrl = TextEditingController();
  final _idempotencyKey = const Uuid().v4();

  bool _loading = true;
  bool _submitting = false;
  String? _error;

  List<VehicleModel> _vehicles = const [];
  List<ServiceCategoryModel> _categories = const [];
  int? _selectedVehicleId;
  int? _selectedCategoryId;
  XFile? _photo;

  @override
  void initState() {
    super.initState();
    _loadPrereqs();
  }

  @override
  void dispose() {
    _pinCtrl.dispose();
    _localityCtrl.dispose();
    _landmarkCtrl.dispose();
    _descCtrl.dispose();
    super.dispose();
  }

  Future<void> _loadPrereqs() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final repo = ref.read(customerRepositoryProvider);
      final results = await Future.wait([repo.listVehicles(), repo.listCategories()]);
      final vehicles = results[0] as List<VehicleModel>;
      final categories = results[1] as List<ServiceCategoryModel>;
      if (mounted) {
        setState(() {
          _vehicles = vehicles;
          _categories = categories;
          _selectedVehicleId = vehicles.isNotEmpty ? vehicles.first.id : null;
          _selectedCategoryId = categories.isNotEmpty ? categories.first.id : null;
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

  /// Request gallery permission ONLY when the user taps "Attach Photo".
  Future<void> _pickPhoto() async {
    final picker = ImagePicker();
    final picked = await picker.pickImage(source: ImageSource.gallery, imageQuality: 85);
    if (picked != null && mounted) {
      setState(() => _photo = picked);
    }
  }

  Future<void> _submit() async {
    if (!_formKey.currentState!.validate()) return;
    if (_selectedVehicleId == null || _selectedCategoryId == null) return;

    setState(() {
      _submitting = true;
      _error = null;
    });
    try {
      final created = await ref.read(customerRepositoryProvider).createRequest(
            vehicleId: _selectedVehicleId!,
            categoryId: _selectedCategoryId!,
            pinCode: _pinCtrl.text,
            locality: _localityCtrl.text,
            landmark: _landmarkCtrl.text,
            description: _descCtrl.text,
            photo: _photo,
            idempotencyKey: _idempotencyKey,
          );
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('Submitted! Reference: ${created.referenceNumber}')),
        );
        context.go('/customer/requests/${created.id}');
      }
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } catch (_) {
      if (mounted) setState(() => _error = 'Network error. Your details are preserved—please retry.');
    } finally {
      if (mounted) setState(() => _submitting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Request Assistance')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _vehicles.isEmpty
              ? Center(
                  child: Padding(
                    padding: const EdgeInsets.all(20),
                    child: Column(
                      mainAxisSize: MainAxisSize.min,
                      children: [
                        const Text('Add a vehicle before requesting assistance.'),
                        const SizedBox(height: 12),
                        ElevatedButton(
                          onPressed: () => context.push('/customer/vehicles').then((_) => _loadPrereqs()),
                          child: const Text('Add Vehicle'),
                        ),
                      ],
                    ),
                  ),
                )
              : SingleChildScrollView(
                  padding: const EdgeInsets.all(16),
                  child: Form(
                    key: _formKey,
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.stretch,
                      children: [
                        if (_error != null) ...[
                          Container(
                            padding: const EdgeInsets.all(12),
                            decoration: BoxDecoration(
                              color: Colors.red.shade50,
                              borderRadius: BorderRadius.circular(8),
                            ),
                            child: Text(_error!, style: TextStyle(color: Colors.red.shade900)),
                          ),
                          const SizedBox(height: 12),
                        ],
                        DropdownButtonFormField<int>(
                          value: _selectedVehicleId,
                          decoration: const InputDecoration(labelText: '1. Select Vehicle'),
                          items: _vehicles
                              .map((v) => DropdownMenuItem(
                                    value: v.id,
                                    child: Text('${v.make} ${v.model} (${v.registrationNumber})'),
                                  ))
                              .toList(),
                          onChanged: (v) => setState(() => _selectedVehicleId = v),
                        ),
                        const SizedBox(height: 12),
                        DropdownButtonFormField<int>(
                          value: _selectedCategoryId,
                          decoration: const InputDecoration(labelText: '2. Service Category'),
                          items: _categories
                              .map((c) => DropdownMenuItem(value: c.id, child: Text(c.name)))
                              .toList(),
                          onChanged: (v) => setState(() => _selectedCategoryId = v),
                        ),
                        const SizedBox(height: 12),
                        TextFormField(
                          controller: _pinCtrl,
                          keyboardType: TextInputType.number,
                          maxLength: 6,
                          decoration: const InputDecoration(labelText: 'PIN Code (6 digits)'),
                          validator: (v) => (v == null || v.trim().length != 6) ? 'Enter 6-digit PIN' : null,
                        ),
                        const SizedBox(height: 10),
                        TextFormField(
                          controller: _localityCtrl,
                          decoration: const InputDecoration(labelText: 'Locality / Area'),
                          validator: (v) => (v == null || v.trim().length < 2) ? 'Required' : null,
                        ),
                        const SizedBox(height: 10),
                        TextFormField(
                          controller: _landmarkCtrl,
                          decoration: const InputDecoration(labelText: 'Nearest Landmark'),
                          validator: (v) => (v == null || v.trim().length < 2) ? 'Required' : null,
                        ),
                        const SizedBox(height: 10),
                        TextFormField(
                          controller: _descCtrl,
                          maxLines: 3,
                          decoration: const InputDecoration(labelText: '3. Problem Description'),
                          validator: (v) => (v == null || v.trim().length < 5) ? 'Min 5 characters' : null,
                        ),
                        const SizedBox(height: 12),
                        OutlinedButton.icon(
                          onPressed: _submitting ? null : _pickPhoto,
                          icon: const Icon(Icons.photo_library_outlined),
                          label: Text(_photo == null ? 'Attach Optional Photo' : 'Photo: ${_photo!.name}'),
                        ),
                        const SizedBox(height: 18),
                        ElevatedButton(
                          onPressed: _submitting ? null : _submit,
                          child: _submitting
                              ? const SizedBox(
                                  height: 22,
                                  width: 22,
                                  child: CircularProgressIndicator(strokeWidth: 2),
                                )
                              : const Text('Confirm & Submit Request'),
                        ),
                      ],
                    ),
                  ),
                ),
    );
  }
}
