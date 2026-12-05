import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/network/api_exception.dart';
import '../../models/domain_models.dart';
import '../../providers/app_providers.dart';
import '../../widgets/status_badge.dart';

class RequestDetailScreen extends ConsumerStatefulWidget {
  final int requestId;

  const RequestDetailScreen({super.key, required this.requestId});

  @override
  ConsumerState<RequestDetailScreen> createState() => _RequestDetailScreenState();
}

class _RequestDetailScreenState extends ConsumerState<RequestDetailScreen>
    with WidgetsBindingObserver {
  bool _loading = true;
  bool _busy = false;
  String? _error;
  BreakdownRequestModel? _req;
  List<MatchedProviderModel> _matches = const [];
  String _matchMessage = '';
  List<QuotationModel> _quotations = const [];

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
      final repo = ref.read(customerRepositoryProvider);
      final req = await repo.getRequest(widget.requestId);
      List<MatchedProviderModel> matches = const [];
      String matchMsg = '';
      if (req.status == 'PENDING') {
        final res = await repo.getMatches(req.id);
        matches = res.items;
        matchMsg = res.message;
      }
      final quotes = await repo.listQuotations(req.id);
      if (mounted) {
        setState(() {
          _req = req;
          _matches = matches;
          _matchMessage = matchMsg;
          _quotations = quotes;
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

  Future<void> _runAction(Future<void> Function() action, String successMsg) async {
    setState(() => _busy = true);
    try {
      await action();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(successMsg)));
      }
      await _load();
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
      appBar: AppBar(title: Text(_req?.referenceNumber ?? 'Request Details')),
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
                      Card(
                        child: Padding(
                          padding: const EdgeInsets.all(16),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Row(
                                mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                children: [
                                  Text(_req!.referenceNumber, style: Theme.of(context).textTheme.titleMedium),
                                  StatusBadge(status: _req!.status),
                                ],
                              ),
                              const SizedBox(height: 8),
                              Text('${_req!.locality} (${_req!.pinCode}) • ${_req!.landmark}'),
                              const SizedBox(height: 6),
                              Text(_req!.description),
                              if (_req!.status == 'PENDING') ...[
                                const SizedBox(height: 12),
                                OutlinedButton(
                                  onPressed: _busy
                                      ? null
                                      : () => _runAction(
                                            () => ref.read(customerRepositoryProvider).cancelRequest(_req!.id),
                                            'Request cancelled.',
                                          ),
                                  child: const Text('Cancel Request'),
                                ),
                              ],
                            ],
                          ),
                        ),
                      ),
                      if (_req!.status == 'PENDING') ...[
                        const SizedBox(height: 16),
                        Text('Eligible Providers', style: Theme.of(context).textTheme.titleMedium),
                        const SizedBox(height: 6),
                        if (_matches.isEmpty)
                          Card(
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: Text(_matchMessage.isEmpty ? 'No matching providers right now.' : _matchMessage),
                            ),
                          )
                        else
                          ..._matches.map(
                            (m) => Card(
                              child: Padding(
                                padding: const EdgeInsets.all(14),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Text(m.businessName, style: const TextStyle(fontWeight: FontWeight.bold)),
                                    const SizedBox(height: 4),
                                    Text(m.whyMatches, style: Theme.of(context).textTheme.bodySmall),
                                    const SizedBox(height: 6),
                                    Text(
                                      'Estimate: ₹${m.indicativeMinPrice ~/ 100}–₹${m.indicativeMaxPrice ~/ 100}'
                                      '${m.ratingAvg != null ? ' • Rating: ${m.ratingAvg!.toStringAsFixed(1)} (${m.ratingCount})' : ''}',
                                    ),
                                    const SizedBox(height: 10),
                                    ElevatedButton(
                                      onPressed: _busy
                                          ? null
                                          : () => _runAction(
                                                () => ref.read(customerRepositoryProvider).selectProvider(
                                                      requestId: _req!.id,
                                                      providerId: m.providerId,
                                                    ),
                                                'Provider selected and offer sent!',
                                              ),
                                      child: const Text('Choose Provider'),
                                    ),
                                  ],
                                ),
                              ),
                            ),
                          ),
                      ],
                      if (_quotations.isNotEmpty) ...[
                        const SizedBox(height: 16),
                        Text('Quotations', style: Theme.of(context).textTheme.titleMedium),
                        ..._quotations.map(
                          (q) => Card(
                            child: Padding(
                              padding: const EdgeInsets.all(14),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                    children: [
                                      Text('Version ${q.version}: ₹${(q.amount / 100).toStringAsFixed(2)}'),
                                      StatusBadge(status: q.status),
                                    ],
                                  ),
                                  if (q.notes != null) Text(q.notes!),
                                  if (q.status == 'PROPOSED') ...[
                                    const SizedBox(height: 10),
                                    Row(
                                      children: [
                                        Expanded(
                                          child: ElevatedButton(
                                            onPressed: _busy
                                                ? null
                                                : () => _runAction(
                                                      () => ref.read(customerRepositoryProvider).decideQuotation(
                                                            requestId: _req!.id,
                                                            decision: 'ACCEPT',
                                                          ),
                                                      'Quotation accepted.',
                                                    ),
                                            child: const Text('Accept'),
                                          ),
                                        ),
                                        const SizedBox(width: 8),
                                        Expanded(
                                          child: OutlinedButton(
                                            onPressed: _busy
                                                ? null
                                                : () => _runAction(
                                                      () => ref.read(customerRepositoryProvider).decideQuotation(
                                                            requestId: _req!.id,
                                                            decision: 'DECLINE',
                                                          ),
                                                      'Quotation declined.',
                                                    ),
                                            child: const Text('Decline'),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          ),
                        ),
                      ],
                      if (_req!.status == 'COMPLETED') ...[
                        const SizedBox(height: 16),
                        ElevatedButton.icon(
                          onPressed: _busy
                              ? null
                              : () async {
                                  await _runAction(
                                    () => ref.read(customerRepositoryProvider).submitReview(
                                          requestId: _req!.id,
                                          rating: 5,
                                          comment: 'Completed via RoadResQ Android',
                                        ),
                                    'Review submitted!',
                                  );
                                },
                          icon: const Icon(Icons.star_outline),
                          label: const Text('Submit 5-Star Review'),
                        ),
                      ],
                    ],
                  ),
                ),
    );
  }
}
