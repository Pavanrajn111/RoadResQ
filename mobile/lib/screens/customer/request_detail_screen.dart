import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/network/api_exception.dart';
import '../../core/ui/status_labels.dart';
import '../../models/domain_models.dart';
import '../../providers/app_providers.dart';
import '../../widgets/request_timeline.dart';
import '../../widgets/shared_states.dart';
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

  String _sortBy = 'price';
  final Set<int> _compareIds = <int>{};
  Timer? _pollTimer;
  bool _refreshing = false;

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addObserver(this);
    _load();
    _pollTimer = Timer.periodic(const Duration(seconds: 5), (_) {
      if (mounted && WidgetsBinding.instance.lifecycleState == AppLifecycleState.resumed) {
        _load(silent: true);
      }
    });
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _pollTimer?.cancel();
    super.dispose();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) {
      _load();
    }
  }

  Future<void> _load({bool silent = false}) async {
    if (_refreshing) return;
    _refreshing = true;
    if (!silent) {
      setState(() {
        _loading = true;
        _error = null;
      });
    }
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
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted && (!silent || _req == null)) {
        setState(() {
          _error = e.message;
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted && (!silent || _req == null)) {
        setState(() {
          _error = 'Unable to load request details.';
          _loading = false;
        });
      }
    } finally {
      _refreshing = false;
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

  Future<void> _openContact(String scheme, String phone) async {
    final normalized = phone.replaceAll(RegExp(r'[^0-9+]'), '');
    final whatsappNumber = normalized.startsWith('+')
        ? normalized.substring(1)
        : normalized.length == 10
            ? '91$normalized'
            : normalized;
    final uri = scheme == 'whatsapp'
        ? Uri.parse('https://wa.me/$whatsappNumber')
        : Uri(scheme: 'tel', path: normalized);
    if (!await launchUrl(uri, mode: LaunchMode.externalApplication) && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        const SnackBar(content: Text('Unable to open the contact app.')),
      );
    }
  }

  Future<bool> _confirmDialog(String title, String message, String confirmLabel) async {
    final result = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(title),
        content: Text(message),
        actions: [
          TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Keep')),
          ElevatedButton(onPressed: () => Navigator.of(ctx).pop(true), child: Text(confirmLabel)),
        ],
      ),
    );
    return result == true;
  }

  Future<String?> _reasonDialog(String title) async {
    final controller = TextEditingController();
    final reason = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text(title),
        content: TextField(
          controller: controller,
          autofocus: true,
          maxLength: 255,
          decoration: const InputDecoration(labelText: 'Reason (required)'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Keep request')),
          ElevatedButton(
            onPressed: () {
              if (controller.text.trim().length >= 2) {
                Navigator.pop(ctx, controller.text.trim());
              }
            },
            child: const Text('Continue'),
          ),
        ],
      ),
    );
    controller.dispose();
    return reason;
  }

  Future<void> _showReviewDialog() async {
    int selectedRating = 5;
    final commentCtrl = TextEditingController();
    final submitted = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: const Text('Rate Service'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Row(
                mainAxisAlignment: MainAxisAlignment.center,
                children: List.generate(
                  5,
                  (i) => IconButton(
                    icon: Icon(i < selectedRating ? Icons.star : Icons.star_border, color: Colors.amber),
                    onPressed: () => setDialogState(() => selectedRating = i + 1),
                  ),
                ),
              ),
              TextField(
                controller: commentCtrl,
                maxLines: 3,
                decoration: const InputDecoration(labelText: 'Optional feedback'),
              ),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.of(ctx).pop(false), child: const Text('Cancel')),
            ElevatedButton(onPressed: () => Navigator.of(ctx).pop(true), child: const Text('Submit')),
          ],
        ),
      ),
    );

    if (submitted == true && _req != null) {
      await _runAction(
        () => ref.read(customerRepositoryProvider).submitReview(
              requestId: _req!.id,
              rating: selectedRating,
              comment: commentCtrl.text.trim().isEmpty ? null : commentCtrl.text.trim(),
            ),
        'Review submitted!',
      );
    }
  }

  void _showComparisonSheet(List<MatchedProviderModel> selected) {
    showModalBottomSheet<void>(
      context: context,
      builder: (ctx) => Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Provider Comparison', style: Theme.of(ctx).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w700)),
            const SizedBox(height: 12),
            Row(
              children: selected
                  .map(
                    (p) => Expanded(
                      child: Card(
                        child: Padding(
                          padding: const EdgeInsets.all(12),
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(p.businessName, style: const TextStyle(fontWeight: FontWeight.w700)),
                              if (p.isDemo)
                                const Padding(
                                  padding: EdgeInsets.only(top: 4),
                                  child: Text(
                                    'Demo Provider (Sample)',
                                    style: TextStyle(fontSize: 11, fontWeight: FontWeight.w600, color: Colors.orange),
                                  ),
                                ),
                              if (p.address != null && p.address!.isNotEmpty) ...[
                                const SizedBox(height: 4),
                                Text(p.address!, style: Theme.of(ctx).textTheme.bodySmall),
                              ],
                              const SizedBox(height: 6),
                              Text('Estimate: ₹${p.indicativeMinPrice ~/ 100}–₹${p.indicativeMaxPrice ~/ 100}'),
                              const SizedBox(height: 4),
                              Text(
                                p.ratingAvg != null && p.ratingCount >= 3
                                    ? 'Rating: ${p.ratingAvg!.toStringAsFixed(1)} (${p.ratingCount})'
                                    : 'Rating: Not enough reviews',
                              ),
                              const SizedBox(height: 4),
                              Text(p.whyMatches, style: Theme.of(ctx).textTheme.bodySmall),
                            ],
                          ),
                        ),
                      ),
                    ),
                  )
                  .toList(),
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final hasValidRatings = _matches.any((m) => m.ratingAvg != null && m.ratingCount >= 3);
    final sortedMatches = [..._matches]..sort((a, b) {
        if (_sortBy == 'rating' && hasValidRatings) {
          return (b.ratingAvg ?? 0).compareTo(a.ratingAvg ?? 0);
        }
        return a.indicativeMinPrice.compareTo(b.indicativeMinPrice);
      });

    return Scaffold(
      appBar: AppBar(title: Text(_req?.referenceNumber ?? 'Request Details')),
      body: _loading
          ? const Padding(
              padding: EdgeInsets.all(16),
              child: Column(children: [SkeletonCard(height: 130), SkeletonCard(height: 180)]),
            )
          : _error != null
              ? ErrorRetryView(message: _error!, onRetry: _load)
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
                              const SizedBox(height: 6),
                              Text(
                                StatusLabels.of(_req!.status).nextActionHint,
                                style: Theme.of(context).textTheme.bodySmall,
                              ),
                              const Divider(height: 18),
                              Text('${_req!.locality} (${_req!.pinCode}) • ${_req!.landmark}'),
                              if (_req!.assignedProviderPhone != null && _req!.status != 'PENDING') ...[
                                const SizedBox(height: 8),
                                Text(_req!.assignedProviderName ?? 'Assigned provider'),
                                Wrap(
                                  spacing: 8,
                                  children: [
                                    OutlinedButton.icon(
                                      onPressed: () => _openContact('tel', _req!.assignedProviderPhone!),
                                      icon: const Icon(Icons.call_outlined),
                                      label: Text('Call ${_req!.assignedProviderPhone}'),
                                    ),
                                    OutlinedButton.icon(
                                      onPressed: () => _openContact('whatsapp', _req!.assignedProviderPhone!),
                                      icon: const Icon(Icons.chat_outlined),
                                      label: const Text('WhatsApp'),
                                    ),
                                  ],
                                ),
                              ],
                              const SizedBox(height: 6),
                              Text(_req!.description),
                              if (['PENDING', 'ACCEPTED', 'ON_THE_WAY'].contains(_req!.status)) ...[
                                const SizedBox(height: 12),
                                OutlinedButton(
                                  onPressed: _busy
                                      ? null
                                      : () async {
                                          final reason = await _reasonDialog('Cancel request?');
                                          if (reason != null) {
                                            await _runAction(
                                              () => ref.read(customerRepositoryProvider).cancelRequest(_req!.id, note: reason),
                                              'Request cancelled.',
                                            );
                                          }
                                        },
                                  child: const Text('Cancel Request'),
                                ),
                                if (_req!.assignedProviderId != null && ['ACCEPTED', 'ON_THE_WAY'].contains(_req!.status))
                                  OutlinedButton(
                                    onPressed: _busy
                                        ? null
                                        : () async {
                                            final reason = await _reasonDialog('Switch provider?');
                                            if (reason != null) {
                                              await _runAction(
                                                () => ref.read(customerRepositoryProvider).switchProvider(
                                                      requestId: _req!.id,
                                                      note: reason,
                                                    ),
                                                'Your request is open for another provider.',
                                              );
                                            }
                                          },
                                    child: const Text('Switch Provider'),
                                  ),
                              ],
                            ],
                          ),
                        ),
                      ),
                      const SizedBox(height: 12),
                      RequestTimeline(currentStatus: _req!.status),
                      if (_req!.status == 'PENDING') ...[
                        const SizedBox(height: 16),
                        Row(
                          mainAxisAlignment: MainAxisAlignment.spaceBetween,
                          children: [
                            Text('Eligible Providers', style: Theme.of(context).textTheme.titleMedium),
                            if (_matches.length > 1)
                              DropdownButton<String>(
                                value: _sortBy,
                                underline: const SizedBox.shrink(),
                                items: [
                                  const DropdownMenuItem(value: 'price', child: Text('Sort: Price')),
                                  if (hasValidRatings) const DropdownMenuItem(value: 'rating', child: Text('Sort: Rating')),
                                ],
                                onChanged: (v) {
                                  if (v != null) setState(() => _sortBy = v);
                                },
                              ),
                          ],
                        ),
                        if (_compareIds.length == 2) ...[
                          const SizedBox(height: 6),
                          OutlinedButton.icon(
                            onPressed: () {
                              final selected = sortedMatches.where((m) => _compareIds.contains(m.providerId)).toList();
                              if (selected.length == 2) _showComparisonSheet(selected);
                            },
                            icon: const Icon(Icons.compare_arrows),
                            label: const Text('Compare 2 Selected Providers'),
                          ),
                        ],
                        const SizedBox(height: 6),
                        if (sortedMatches.isEmpty)
                          Card(
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: Text(_matchMessage.isEmpty ? 'No matching providers right now.' : _matchMessage),
                            ),
                          )
                        else
                          ...sortedMatches.map(
                            (m) => Card(
                              child: Padding(
                                padding: const EdgeInsets.all(14),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                      children: [
                                        Expanded(
                                          child: Text(m.businessName, style: const TextStyle(fontWeight: FontWeight.bold)),
                                        ),
                                        if (sortedMatches.length > 1)
                                          Checkbox(
                                            value: _compareIds.contains(m.providerId),
                                            onChanged: (checked) {
                                              setState(() {
                                                if (checked == true) {
                                                  if (_compareIds.length >= 2) _compareIds.remove(_compareIds.first);
                                                  _compareIds.add(m.providerId);
                                                } else {
                                                  _compareIds.remove(m.providerId);
                                                }
                                              });
                                            },
                                          ),
                                      ],
                                    ),
                                    Text(m.whyMatches, style: Theme.of(context).textTheme.bodySmall),
                                    const SizedBox(height: 6),
                                    Text(
                                      'Indicative estimate: ₹${m.indicativeMinPrice ~/ 100}–₹${m.indicativeMaxPrice ~/ 100}'
                                      '${m.ratingAvg != null && m.ratingCount >= 3 ? ' • Rating: ${m.ratingAvg!.toStringAsFixed(1)} (${m.ratingCount})' : ''}',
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
                                                : () async {
                                                    if (await _confirmDialog(
                                                      'Decline quotation?',
                                                      'The provider can revise the quotation or you may cancel the request.',
                                                      'Decline',
                                                    )) {
                                                      await _runAction(
                                                        () => ref.read(customerRepositoryProvider).decideQuotation(
                                                              requestId: _req!.id,
                                                              decision: 'DECLINE',
                                                            ),
                                                        'Quotation declined.',
                                                      );
                                                    }
                                                  },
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
                          onPressed: _busy ? null : _showReviewDialog,
                          icon: const Icon(Icons.star_outline),
                          label: const Text('Rate & Review Service'),
                        ),
                      ],
                    ],
                  ),
                ),
    );
  }
}
