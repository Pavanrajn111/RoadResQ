import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../core/ui/service_category_meta.dart';
import '../../models/domain_models.dart';
import '../../providers/app_providers.dart';
import '../../widgets/shared_states.dart';

class VehicleListScreen extends ConsumerStatefulWidget {
  const VehicleListScreen({super.key});

  @override
  ConsumerState<VehicleListScreen> createState() => _VehicleListScreenState();
}

class _VehicleListScreenState extends ConsumerState<VehicleListScreen> {
  bool _loading = true;
  String? _error;
  List<VehicleModel> _vehicles = const [];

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
      final list = await ref.read(customerRepositoryProvider).listVehicles();
      if (mounted) setState(() => _vehicles = list);
    } on ApiException catch (e) {
      if (mounted) setState(() => _error = e.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  Future<void> _showAddDialog() async {
    String type = 'TWO_WHEELER';
    final makeCtrl = TextEditingController();
    final modelCtrl = TextEditingController();
    final regCtrl = TextEditingController();
    final formKey = GlobalKey<FormState>();

    final saved = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Add Vehicle'),
        content: Form(
          key: formKey,
          child: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  value: type,
                  items: const [
                    DropdownMenuItem(value: 'TWO_WHEELER', child: Text('Two-Wheeler')),
                    DropdownMenuItem(value: 'FOUR_WHEELER', child: Text('Four-Wheeler')),
                  ],
                  onChanged: (v) => type = v ?? 'TWO_WHEELER',
                ),
                const SizedBox(height: 8),
                TextFormField(
                  controller: makeCtrl,
                  decoration: const InputDecoration(labelText: 'Make (e.g. Honda)'),
                  validator: (v) => (v == null || v.trim().isEmpty) ? 'Required' : null,
                ),
                const SizedBox(height: 8),
                TextFormField(
                  controller: modelCtrl,
                  decoration: const InputDecoration(labelText: 'Model (e.g. Activa 6G)'),
                  validator: (v) => (v == null || v.trim().isEmpty) ? 'Required' : null,
                ),
                const SizedBox(height: 8),
                TextFormField(
                  controller: regCtrl,
                  decoration: const InputDecoration(labelText: 'Registration No. (e.g. KA01AB1234)'),
                  validator: (v) => (v == null || v.trim().length < 4) ? 'Min 4 chars' : null,
                ),
              ],
            ),
          ),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          ElevatedButton(
            onPressed: () async {
              if (!formKey.currentState!.validate()) return;
              await ref.read(customerRepositoryProvider).addVehicle(
                    vehicleType: type,
                    make: makeCtrl.text,
                    model: modelCtrl.text,
                    registrationNumber: regCtrl.text,
                  );
              if (ctx.mounted) Navigator.pop(ctx, true);
            },
            child: const Text('Save'),
          ),
        ],
      ),
    );
    if (saved == true) {
      await _load();
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('My Vehicles')),
      floatingActionButton: FloatingActionButton.extended(
        onPressed: _showAddDialog,
        icon: const Icon(Icons.add),
        label: const Text('Add Vehicle'),
      ),
      body: _loading
          ? const Padding(
              padding: EdgeInsets.all(16),
              child: Column(children: [SkeletonCard(), SkeletonCard()]),
            )
          : _error != null
              ? ErrorRetryView(message: _error!, onRetry: _load)
              : _vehicles.isEmpty
                  ? EmptyStateView(
                      icon: Icons.directions_car_outlined,
                      title: 'No vehicles saved yet',
                      message: 'Add a two-wheeler or four-wheeler for faster breakdown reporting.',
                      actionLabel: 'Add Vehicle',
                      onAction: _showAddDialog,
                    )
                  : ListView.builder(
                      padding: const EdgeInsets.all(16),
                      itemCount: _vehicles.length,
                      itemBuilder: (_, i) {
                        final v = _vehicles[i];
                        return Card(
                          margin: const EdgeInsets.only(bottom: 10),
                          child: ListTile(
                            leading: CircleAvatar(
                              backgroundColor: RoadResQColors.amber.withValues(alpha: 0.18),
                              foregroundColor: RoadResQColors.navy,
                              child: Icon(ServiceCategoryMeta.vehicleIcon(v.vehicleType)),
                            ),
                            title: Row(
                              children: [
                                Flexible(
                                  child: Text(
                                    '${v.make} ${v.model}',
                                    style: const TextStyle(fontWeight: FontWeight.w700),
                                    overflow: TextOverflow.ellipsis,
                                  ),
                                ),
                                if (i == 0) ...[
                                  const SizedBox(width: 8),
                                  Container(
                                    padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
                                    decoration: BoxDecoration(
                                      color: RoadResQColors.amber.withValues(alpha: 0.2),
                                      borderRadius: BorderRadius.circular(999),
                                    ),
                                    child: const Text(
                                      'Default',
                                      style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700),
                                    ),
                                  ),
                                ],
                              ],
                            ),
                            subtitle: Text('${v.registrationNumber} • ${v.vehicleType == 'TWO_WHEELER' ? 'Two-Wheeler' : 'Four-Wheeler'}'),
                            trailing: IconButton(
                              icon: const Icon(Icons.delete_outline, color: RoadResQColors.danger),
                              onPressed: () async {
                                await ref.read(customerRepositoryProvider).deleteVehicle(v.id);
                                await _load();
                              },
                            ),
                          ),
                        );
                      },
                    ),
    );
  }
}
