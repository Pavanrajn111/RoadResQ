import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/network/api_exception.dart';
import '../../core/theme/app_theme.dart';
import '../../providers/app_providers.dart';
import '../../widgets/service_category_icon.dart';
import '../../widgets/shared_states.dart';

class ProviderServicesAreasScreen extends ConsumerStatefulWidget {
  const ProviderServicesAreasScreen({super.key});

  @override
  ConsumerState<ProviderServicesAreasScreen> createState() => _ProviderServicesAreasScreenState();
}

class _ProviderServicesAreasScreenState extends ConsumerState<ProviderServicesAreasScreen> {
  bool _loading = true;
  String? _error;
  List<Map<String, dynamic>> _services = const [];
  List<Map<String, dynamic>> _areas = const [];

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
      final repo = ref.read(providerRepositoryProvider);
      final res = await Future.wait([repo.listMyServices(), repo.listMyAreas()]);
      if (mounted) {
        setState(() {
          _services = res[0];
          _areas = res[1];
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

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Services & PIN Areas')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(child: Text(_error!))
              : RefreshIndicator(
                  onRefresh: _load,
                  child: ListView(
                    padding: const EdgeInsets.all(16),
                    children: [
                      Text('Active Services', style: Theme.of(context).textTheme.titleMedium),
                      const SizedBox(height: 8),
                      if (_services.isEmpty)
                        const EmptyStateView(
                          icon: Icons.miscellaneous_services_rounded,
                          title: 'No active services',
                          message: 'Add service categories from the web portal or provider settings.',
                        )
                      else
                        ..._services.map((s) {
                          final catName = (s['category_name'] ?? 'Category #${s['category_id']}').toString();
                          return Card(
                            child: ListTile(
                              leading: ServiceCategoryIcon(categoryName: catName, size: 40),
                              title: Text(catName, style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Text(
                                'Estimate: ₹${(s['indicative_min_price'] as num) ~/ 100}–₹${(s['indicative_max_price'] as num) ~/ 100}',
                              ),
                              trailing: IconButton(
                                icon: const Icon(Icons.delete_outline, color: RoadResQColors.danger),
                                onPressed: () async {
                                  await ref.read(providerRepositoryProvider).deleteService((s['id'] as num).toInt());
                                  await _load();
                                },
                              ),
                            ),
                          );
                        }),
                      const SizedBox(height: 20),
                      Text('PIN Coverage Areas', style: Theme.of(context).textTheme.titleMedium),
                      const SizedBox(height: 8),
                      if (_areas.isEmpty)
                        const EmptyStateView(
                          icon: Icons.location_on_outlined,
                          title: 'No PIN areas configured',
                          message: 'Add 6-digit PIN codes to receive breakdown requests in your area.',
                        )
                      else
                        ..._areas.map((a) => Card(
                              child: ListTile(
                                leading: const CircleAvatar(
                                  backgroundColor: Color(0x22FF9F1C),
                                  foregroundColor: RoadResQColors.amber,
                                  child: Icon(Icons.location_on_rounded),
                                ),
                                title: Text('${a['pin_code']} — ${a['locality']}', style: const TextStyle(fontWeight: FontWeight.w600)),
                                trailing: IconButton(
                                  icon: const Icon(Icons.delete_outline, color: RoadResQColors.danger),
                                  onPressed: () async {
                                    await ref.read(providerRepositoryProvider).deleteArea((a['id'] as num).toInt());
                                    await _load();
                                  },
                                ),
                              ),
                            )),
                    ],
                  ),
                ),
    );
  }
}
