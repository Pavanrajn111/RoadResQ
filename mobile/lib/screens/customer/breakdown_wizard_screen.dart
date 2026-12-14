import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:geolocator/geolocator.dart';
import 'package:go_router/go_router.dart';
import 'package:image_picker/image_picker.dart';
import 'package:uuid/uuid.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../core/ui/service_category_meta.dart';
import '../../models/domain_models.dart';
import '../../providers/app_providers.dart';
import '../../widgets/service_category_icon.dart';
import '../../widgets/shared_states.dart';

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

  static const _problemSuggestions = [
    'Flat tyre — spare wheel needed',
    'Battery drained — jump-start needed',
    'Engine won\'t start',
    'Needs flatbed towing',
    'Out of fuel',
  ];

  int _step = 0;
  bool _loading = true;
  bool _submitting = false;
  bool _findingLocation = false;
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
          _selectedVehicleId ??= vehicles.isNotEmpty ? vehicles.first.id : null;
          _selectedCategoryId ??= categories.isNotEmpty ? categories.first.id : null;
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
          _error = 'Unable to load vehicles and categories.';
          _loading = false;
        });
      }
    }
  }

  /// Request gallery permission ONLY when the user taps "Attach Photo".
  Future<void> _pickPhoto() async {
    final picker = ImagePicker();
    final picked = await picker.pickImage(
      source: ImageSource.gallery,
      imageQuality: 82,
      maxWidth: 4096,
      maxHeight: 4096,
    );
    if (picked != null && mounted) {
      setState(() => _photo = picked);
    }
  }

  Future<void> _useMyLocation() async {
    setState(() => _findingLocation = true);
    try {
      if (!await Geolocator.isLocationServiceEnabled()) {
        throw Exception('Turn on device location or enter the PIN and locality manually.');
      }
      var permission = await Geolocator.checkPermission();
      if (permission == LocationPermission.denied) {
        permission = await Geolocator.requestPermission();
      }
      if (permission == LocationPermission.denied || permission == LocationPermission.deniedForever) {
        throw Exception('Location permission was not granted. Enter the PIN and locality manually.');
      }
      final position = await Geolocator.getCurrentPosition(
        locationSettings: const LocationSettings(
          accuracy: LocationAccuracy.low,
          timeLimit: Duration(seconds: 10),
        ),
      );
      final response = await Dio().get<Map<String, dynamic>>(
        'https://nominatim.openstreetmap.org/reverse',
        queryParameters: {
          'format': 'jsonv2',
          'lat': position.latitude,
          'lon': position.longitude,
        },
        options: Options(
          headers: {'User-Agent': 'RoadResQ mobile client'},
          receiveTimeout: const Duration(seconds: 10),
        ),
      );
      final address = response.data?['address'] as Map<String, dynamic>? ?? {};
      final pin = (address['postcode'] ?? '').toString();
      final locality = (address['suburb'] ??
              address['neighbourhood'] ??
              address['village'] ??
              address['town'] ??
              address['city'] ??
              '')
          .toString();
      if (pin.isEmpty || locality.isEmpty) {
        throw Exception('Location found, but PIN/locality could not be identified. Fill them in manually.');
      }
      if (mounted) {
        setState(() {
          _pinCtrl.text = pin;
          _localityCtrl.text = locality;
        });
      }
    } on DioException {
      if (mounted) _showLocationError('Location lookup failed. Enter PIN and locality manually.');
    } catch (error) {
      if (mounted) _showLocationError(error.toString().replaceFirst('Exception: ', ''));
    } finally {
      if (mounted) setState(() => _findingLocation = false);
    }
  }

  void _showLocationError(String message) {
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(message)));
  }

  void _nextStep() {
    if (_step == 2 && !(_formKey.currentState?.validate() ?? false)) {
      return;
    }
    if (_step < 3) {
      setState(() => _step += 1);
    }
  }

  void _prevStep() {
    if (_step > 0) {
      setState(() => _step -= 1);
    }
  }

  Future<void> _submit() async {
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

  VehicleModel? get _selectedVehicle {
    for (final v in _vehicles) {
      if (v.id == _selectedVehicleId) return v;
    }
    return null;
  }

  ServiceCategoryModel? get _selectedCategory {
    for (final c in _categories) {
      if (c.id == _selectedCategoryId) return c;
    }
    return null;
  }

  @override
  Widget build(BuildContext context) {
    final stepTitles = ['1. Vehicle', '2. Service', '3. Location & Problem', '4. Review'];

    return Scaffold(
      appBar: AppBar(title: const Text('Request Assistance')),
      body: _loading
          ? const Padding(
              padding: EdgeInsets.all(16),
              child: Column(children: [SkeletonCard(), SkeletonCard()]),
            )
          : _vehicles.isEmpty
              ? EmptyStateView(
                  icon: Icons.directions_car_outlined,
                  title: 'No vehicles saved yet',
                  message: 'Add a vehicle before requesting roadside assistance.',
                  actionLabel: 'Add Vehicle',
                  onAction: () => context.push('/customer/vehicles').then((_) => _loadPrereqs()),
                )
              : Column(
                  children: [
                    Padding(
                      padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              Text(
                                stepTitles[_step],
                                style: Theme.of(context).textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700),
                              ),
                              Text('Step ${_step + 1} of 4', style: Theme.of(context).textTheme.bodySmall),
                            ],
                          ),
                          const SizedBox(height: 8),
                          LinearProgressIndicator(value: (_step + 1) / 4, minHeight: 6, borderRadius: BorderRadius.circular(4)),
                        ],
                      ),
                    ),
                    Expanded(
                      child: SingleChildScrollView(
                        padding: const EdgeInsets.all(16),
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.stretch,
                          children: [
                            if (_error != null) ...[
                              Card(
                                color: Theme.of(context).colorScheme.errorContainer,
                                child: Padding(
                                  padding: const EdgeInsets.all(12),
                                  child: Text(
                                    _error!,
                                    style: TextStyle(color: Theme.of(context).colorScheme.onErrorContainer),
                                  ),
                                ),
                              ),
                              const SizedBox(height: 12),
                            ],
                            if (_step == 0) _buildVehicleStep(),
                            if (_step == 1) _buildCategoryStep(),
                            if (_step == 2) _buildLocationProblemStep(),
                            if (_step == 3) _buildReviewStep(),
                          ],
                        ),
                      ),
                    ),
                    SafeArea(
                      child: Padding(
                        padding: const EdgeInsets.all(16),
                        child: Row(
                          children: [
                            if (_step > 0) ...[
                              Expanded(
                                child: OutlinedButton(
                                  onPressed: _submitting ? null : _prevStep,
                                  child: const Text('Back'),
                                ),
                              ),
                              const SizedBox(width: 12),
                            ],
                            Expanded(
                              flex: 2,
                              child: _step < 3
                                  ? ElevatedButton(
                                      onPressed: (_step == 0 && _selectedVehicleId == null) ||
                                              (_step == 1 && _selectedCategoryId == null)
                                          ? null
                                          : _nextStep,
                                      child: const Text('Continue'),
                                    )
                                  : ElevatedButton(
                                      onPressed: _submitting ? null : _submit,
                                      child: _submitting
                                          ? const SizedBox(
                                              height: 22,
                                              width: 22,
                                              child: CircularProgressIndicator(strokeWidth: 2),
                                            )
                                          : const Text('Confirm & Submit Request'),
                                    ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ],
                ),
    );
  }

  Widget _buildVehicleStep() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Which vehicle needs assistance?', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 12),
        for (final v in _vehicles)
          Builder(
            builder: (context) {
              final selected = v.id == _selectedVehicleId;
              return Card(
                color: selected ? RoadResQColors.amber.withValues(alpha: 0.12) : null,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(14),
                  side: BorderSide(
                    color: selected ? RoadResQColors.amber : Theme.of(context).dividerColor.withValues(alpha: 0.35),
                    width: selected ? 2 : 1,
                  ),
                ),
                child: ListTile(
                  leading: CircleAvatar(
                    backgroundColor: selected ? RoadResQColors.amber : Theme.of(context).colorScheme.surfaceContainerHighest,
                    foregroundColor: selected ? RoadResQColors.navy : Theme.of(context).colorScheme.onSurface,
                    child: Icon(ServiceCategoryMeta.vehicleIcon(v.vehicleType)),
                  ),
                  title: Text('${v.make} ${v.model}', style: const TextStyle(fontWeight: FontWeight.w700)),
                  subtitle: Text('${v.registrationNumber} • ${v.vehicleType.replaceAll('_', ' ')}'),
                  trailing: selected
                      ? const Icon(Icons.check_circle, color: RoadResQColors.amber)
                      : null,
                  onTap: () => setState(() => _selectedVehicleId = v.id),
                ),
              );
            },
          ),
      ],
    );
  }

  Widget _buildCategoryStep() {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text('Select a service category', style: Theme.of(context).textTheme.titleMedium),
        const SizedBox(height: 12),
        for (final c in _categories)
          Builder(
            builder: (context) {
              final selected = c.id == _selectedCategoryId;
              return Card(
                color: selected ? RoadResQColors.amber.withValues(alpha: 0.12) : null,
                shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(14),
                  side: BorderSide(
                    color: selected ? RoadResQColors.amber : Theme.of(context).dividerColor.withValues(alpha: 0.35),
                    width: selected ? 2 : 1,
                  ),
                ),
                child: ListTile(
                  leading: ServiceCategoryIcon(categoryName: c.name, size: 44),
                  title: Text(c.name, style: const TextStyle(fontWeight: FontWeight.w700)),
                  subtitle: Text(
                    '${c.description.isNotEmpty ? c.description : ServiceCategoryMeta.of(c.name).shortDescription}\n${c.requiresQuotation ? 'Quotation required before work' : 'Indicative estimate shown by provider'}',
                  ),
                  isThreeLine: true,
                  trailing: selected
                      ? const Icon(Icons.check_circle, color: RoadResQColors.amber)
                      : null,
                  onTap: () => setState(() => _selectedCategoryId = c.id),
                ),
              );
            },
          ),
      ],
    );
  }

  Widget _buildLocationProblemStep() {
    return Form(
      key: _formKey,
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          OutlinedButton.icon(
            onPressed: _findingLocation ? null : _useMyLocation,
            icon: _findingLocation
                ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2))
                : const Icon(Icons.my_location),
            label: Text(_findingLocation ? 'Finding location...' : 'Use my location'),
          ),
          const Text(
            'Shares your location with OpenStreetMap for approximate PIN/locality lookup. Verify results; manual entry is always available.',
            style: TextStyle(fontSize: 12),
          ),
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
          const SizedBox(height: 14),
          Text('Common problem suggestions', style: Theme.of(context).textTheme.labelLarge),
          const SizedBox(height: 6),
          Wrap(
            spacing: 8,
            runSpacing: 6,
            children: _problemSuggestions
                .map(
                  (s) => ActionChip(
                    label: Text(s),
                    onPressed: () {
                      setState(() {
                        _descCtrl.text = s;
                      });
                    },
                  ),
                )
                .toList(),
          ),
          const SizedBox(height: 12),
          TextFormField(
            controller: _descCtrl,
            maxLines: 3,
            decoration: const InputDecoration(labelText: 'Problem Description'),
            validator: (v) => (v == null || v.trim().length < 5) ? 'Min 5 characters' : null,
          ),
          const SizedBox(height: 12),
          OutlinedButton.icon(
            onPressed: _submitting ? null : _pickPhoto,
            icon: const Icon(Icons.photo_library_outlined),
            label: Text(_photo == null ? 'Attach Optional Photo' : 'Photo: ${_photo!.name}'),
          ),
        ],
      ),
    );
  }

  Widget _buildReviewStep() {
    final v = _selectedVehicle;
    final c = _selectedCategory;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Review Request Details', style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
            const Divider(height: 20),
            _reviewRow('Vehicle', v == null ? '-' : '${v.make} ${v.model} (${v.registrationNumber})'),
            _reviewRow('Service', c?.name ?? '-'),
            _reviewRow('Location', '${_localityCtrl.text.trim()} (${_pinCtrl.text.trim()})'),
            _reviewRow('Landmark', _landmarkCtrl.text.trim()),
            _reviewRow('Description', _descCtrl.text.trim()),
            _reviewRow('Photo', _photo?.name ?? 'None attached'),
            const SizedBox(height: 10),
            Text(
              'Note: Displayed prices are indicative estimates until a quotation is accepted. Your phone number is shared only after a provider accepts.',
              style: Theme.of(context).textTheme.bodySmall,
            ),
          ],
        ),
      ),
    );
  }

  Widget _reviewRow(String label, String value) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(width: 96, child: Text(label, style: const TextStyle(fontWeight: FontWeight.w600))),
          Expanded(child: Text(value)),
        ],
      ),
    );
  }
}
