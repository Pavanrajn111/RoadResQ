import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/network/api_exception.dart';
import '../../models/domain_models.dart';
import '../../providers/app_providers.dart';
import '../../widgets/status_badge.dart';

class ProviderRequestsScreen extends ConsumerStatefulWidget {
  const ProviderRequestsScreen({super.key});

  @override
  ConsumerState<ProviderRequestsScreen> createState() => _ProviderRequestsScreenState();
}

class _ProviderRequestsScreenState extends ConsumerState<ProviderRequestsScreen> {
  bool _loading = true;
  bool _busy = false;
  String? _error;
  List<({BreakdownRequestModel request, ProviderAttemptModel attempt})> _items = const [];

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
      final list = await ref.read(providerRepositoryProvider).listRequests();
      if (mounted) {
        setState(() {
          _items = list;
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

  Future<void> _run(Future<void> Function() fn, String msg) async {
    setState(() => _busy = true);
    try {
      await fn();
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
      await _load();
    } on ApiException catch (e) {
      if (mounted) ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(e.message)));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _promptReject(int requestId) async {
    final ctrl = TextEditingController();
    final reason = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Reject Request'),
        content: TextField(
          controller: ctrl,
          decoration: const InputDecoration(labelText: 'Rejection reason'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
          ElevatedButton(
            onPressed: () => Navigator.pop(ctx, ctrl.text.trim()),
            child: const Text('Reject'),
          ),
        ],
      ),
    );
    if (reason != null && reason.isNotEmpty) {
      await _run(() => ref.read(providerRepositoryProvider).rejectRequest(requestId, reason), 'Request rejected.');
    }
  }

  Future<void> _promptQuotation(int requestId) async {
    final amtCtrl = TextEditingController();
    final notesCtrl = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Submit Quotation'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(
              controller: amtCtrl,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(labelText: 'Amount (INR)'),
            ),
            const SizedBox(height: 8),
            TextField(
              controller: notesCtrl,
              decoration: const InputDecoration(labelText: 'Notes (optional)'),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Cancel')),
          ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Send')),
        ],
      ),
    );
    if (ok == true) {
      final rupees = double.tryParse(amtCtrl.text.trim()) ?? -1;
      if (rupees >= 0) {
        await _run(
          () => ref.read(providerRepositoryProvider).submitQuotation(
                requestId: requestId,
                amountPaise: (rupees * 100).round(),
                notes: notesCtrl.text,
              ),
          'Quotation sent.',
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Assigned & Offered Requests')),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : _error != null
              ? Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [Text(_error!), TextButton(onPressed: _load, child: const Text('Retry'))],
                  ),
                )
              : _items.isEmpty
                  ? const Center(child: Text('No requests offered or assigned yet.'))
                  : RefreshIndicator(
                      onRefresh: _load,
                      child: ListView.builder(
                        padding: const EdgeInsets.all(16),
                        itemCount: _items.length,
                        itemBuilder: (_, i) {
                          final item = _items[i];
                          final r = item.request;
                          final a = item.attempt;
                          return Card(
                            margin: const EdgeInsets.only(bottom: 12),
                            child: Padding(
                              padding: const EdgeInsets.all(14),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Row(
                                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                    children: [
                                      Text(r.referenceNumber, style: const TextStyle(fontWeight: FontWeight.bold)),
                                      StatusBadge(status: a.outcome == 'ACCEPTED' ? r.status : a.outcome),
                                    ],
                                  ),
                                  const SizedBox(height: 6),
                                  Text('${r.locality} (${r.pinCode}) • ${r.landmark}'),
                                  Text(r.description),
                                  if (a.outcome == 'OFFERED') ...[
                                    const SizedBox(height: 6),
                                    Text('Time remaining: ${a.secondsRemaining}s', style: const TextStyle(fontWeight: FontWeight.w600)),
                                    const SizedBox(height: 8),
                                    Row(
                                      children: [
                                        Expanded(
                                          child: ElevatedButton(
                                            onPressed: _busy ? null : () => _run(() => ref.read(providerRepositoryProvider).acceptRequest(r.id), 'Request accepted!'),
                                            child: const Text('Accept'),
                                          ),
                                        ),
                                        const SizedBox(width: 8),
                                        Expanded(
                                          child: OutlinedButton(
                                            onPressed: _busy ? null : () => _promptReject(r.id),
                                            child: const Text('Reject'),
                                          ),
                                        ),
                                      ],
                                    ),
                                  ] else if (a.outcome == 'NO_RESPONSE') ...[
                                    const SizedBox(height: 6),
                                    const Text('Response window expired (NO_RESPONSE).', style: TextStyle(color: Colors.red)),
                                  ] else if (a.outcome == 'ACCEPTED' && !r.isTerminal) ...[
                                    const SizedBox(height: 10),
                                    Wrap(
                                      spacing: 8,
                                      runSpacing: 8,
                                      children: [
                                        if (r.status == 'ACCEPTED' || r.status == 'ON_THE_WAY')
                                          OutlinedButton(
                                            onPressed: _busy ? null : () => _promptQuotation(r.id),
                                            child: const Text('Send Quotation'),
                                          ),
                                        if (r.status == 'ACCEPTED')
                                          ElevatedButton(
                                            onPressed: _busy ? null : () => _run(() => ref.read(providerRepositoryProvider).updateStatus(r.id, 'ON_THE_WAY'), 'Marked On The Way'),
                                            child: const Text('On The Way'),
                                          ),
                                        if (r.status == 'ON_THE_WAY')
                                          ElevatedButton(
                                            onPressed: _busy ? null : () => _run(() => ref.read(providerRepositoryProvider).updateStatus(r.id, 'WORK_STARTED'), 'Marked Work Started'),
                                            child: const Text('Start Work'),
                                          ),
                                        if (r.status == 'WORK_STARTED')
                                          ElevatedButton(
                                            onPressed: _busy ? null : () => _run(() => ref.read(providerRepositoryProvider).updateStatus(r.id, 'COMPLETED'), 'Job Completed!'),
                                            child: const Text('Complete Job'),
                                          ),
                                      ],
                                    ),
                                  ],
                                ],
                              ),
                            ),
                          );
                        },
                      ),
                    ),
    );
  }
}
