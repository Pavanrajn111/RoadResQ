import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/network/api_exception.dart';
import '../../providers/app_providers.dart';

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
                        const Text('No active services configured.')
                      else
                        ..._services.map((s) => Card(
                              child: ListTile(
                                title: Text((s['category_name'] ?? 'Category #${s['category_id']}').toString()),
                                subtitle: Text(
                                  'Estimate: ₹${(s['indicative_min_price'] as num) ~/ 100}–₹${(s['indicative_max_price'] as num) ~/ 100}',
                                ),
                                trailing: IconButton(
                                  icon: const Icon(Icons.delete_outline),
                                  onPressed: () async {
                                    await ref.read(providerRepositoryProvider).deleteService((s['id'] as num).toInt());
                                    await _load();
                                  },
                                ),
                              ),
                            )),
                      const SizedBox(height: 20),
                      Text('PIN Coverage Areas', style: Theme.of(context).textTheme.titleMedium),
                      const SizedBox(height: 8),
                      if (_areas.isEmpty)
                        const Text('No PIN areas configured.')
                      else
                        ..._areas.map((a) => Card(
                              child: ListTile(
                                title: Text('${a['pin_code']} — ${a['locality']}'),
                                trailing: IconButton(
                                  icon: const Icon(Icons.delete_outline),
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
