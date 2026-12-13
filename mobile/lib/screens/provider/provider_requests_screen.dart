import 'dart:async';

import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter/services.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/network/api_exception.dart';
import '../../models/domain_models.dart';
import '../../providers/app_providers.dart';
import '../../widgets/status_badge.dart';

class ProviderRequestsScreen extends ConsumerStatefulWidget {
  final int? focusRequestId;

  const ProviderRequestsScreen({super.key, this.focusRequestId});

  @override
  ConsumerState<ProviderRequestsScreen> createState() => _ProviderRequestsScreenState();
}

class _ProviderRequestsScreenState extends ConsumerState<ProviderRequestsScreen>
    with WidgetsBindingObserver {
  bool _loading = true;
  bool _busy = false;
  String? _error;
  List<({BreakdownRequestModel request, ProviderAttemptModel attempt})> _items = const [];
  Timer? _pollTimer;
  Timer? _countdownTimer;
  bool _refreshing = false;
  Set<int> _offeredIds = <int>{};
  bool _hasLoadedOffers = false;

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
    _countdownTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && WidgetsBinding.instance.lifecycleState == AppLifecycleState.resumed) {
        setState(() {});
      }
    });
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    _pollTimer?.cancel();
    _countdownTimer?.cancel();
    super.dispose();
  }

  int _remainingSeconds(ProviderAttemptModel attempt) {
    final expiresAt = DateTime.tryParse(attempt.expiresAt);
    if (expiresAt == null) return attempt.secondsRemaining;
    return expiresAt.difference(DateTime.now()).inSeconds.clamp(0, 3600);
  }

  Future<void> _contactCustomer(String phone, {bool whatsapp = false}) async {
    final normalized = phone.replaceAll(RegExp(r'[^0-9+]'), '');
    final number = normalized.startsWith('+')
        ? normalized.substring(1)
        : normalized.length == 10
            ? '91$normalized'
            : normalized;
    final uri = whatsapp
        ? Uri.parse('https://wa.me/$number')
        : Uri(scheme: 'tel', path: normalized);
    if (!await launchUrl(uri, mode: LaunchMode.externalApplication) && mounted) {
      ScaffoldMessenger.of(context).showSnackBar(
        SnackBar(content: Text(whatsapp ? 'Unable to open WhatsApp.' : 'Unable to open the phone app.')),
      );
    }
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.resumed) _load(silent: true);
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
      final list = await ref.read(providerRepositoryProvider).listRequests();
      if (mounted) {
        final nextOffers = list
            .where((item) => item.attempt.outcome == 'OFFERED')
            .map((item) => item.attempt.id)
            .toSet();
        final hasNewOffer = _hasLoadedOffers &&
            nextOffers.any((id) => !_offeredIds.contains(id));
        if (hasNewOffer) {
          await SystemSound.play(SystemSoundType.alert);
        }
        _offeredIds = nextOffers;
        _hasLoadedOffers = true;
        setState(() {
          _items = list;
          _loading = false;
          _error = null;
        });
      }
    } on ApiException catch (e) {
      if (mounted && (!silent || _items.isEmpty)) {
        setState(() {
          _error = e.message;
          _loading = false;
        });
      }
    } finally {
      _refreshing = false;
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
    const reasons = [
      'Currently unavailable',
      'Outside my service area',
      'Service not offered',
      'Vehicle type unsupported',
      'Other',
    ];
    var selectedReason = reasons.first;
    final otherController = TextEditingController();
    final reason = await showDialog<String>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setDialogState) => AlertDialog(
          title: const Text('Reject Request'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<String>(
                value: selectedReason,
                items: reasons.map((reason) => DropdownMenuItem(value: reason, child: Text(reason))).toList(),
                onChanged: (value) => setDialogState(() => selectedReason = value ?? reasons.first),
              ),
              if (selectedReason == 'Other')
                TextField(
                  controller: otherController,
                  maxLength: 255,
                  decoration: const InputDecoration(labelText: 'Reason'),
                ),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Cancel')),
            ElevatedButton(
              onPressed: () {
                final value = selectedReason == 'Other' ? otherController.text.trim() : selectedReason;
                if (value.length >= 2) Navigator.pop(ctx, value);
              },
              child: const Text('Reject'),
            ),
          ],
        ),
      ),
    );
    otherController.dispose();
    if (reason != null) {
      await _run(() => ref.read(providerRepositoryProvider).rejectRequest(requestId, reason), 'Request rejected.');
    }
  }

  Future<void> _promptRelease(int requestId) async {
    final controller = TextEditingController();
    final note = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Release this assignment?'),
        content: TextField(
          controller: controller,
          maxLength: 255,
          decoration: const InputDecoration(labelText: 'Reason (required)'),
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Keep job')),
          ElevatedButton(
            onPressed: () {
              if (controller.text.trim().length >= 2) Navigator.pop(ctx, controller.text.trim());
            },
            child: const Text('Release job'),
          ),
        ],
      ),
    );
    controller.dispose();
    if (note != null) {
      await _run(
        () => ref.read(providerRepositoryProvider).updateStatus(requestId, 'CANCELLED', note: note),
        'Assignment released; the customer can choose another provider.',
      );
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
    final visibleItems = widget.focusRequestId == null
        ? _items
        : _items.where((item) => item.request.id == widget.focusRequestId).toList();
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
              : visibleItems.isEmpty
                  ? const Center(child: Text('No requests offered or assigned yet.'))
                  : RefreshIndicator(
                      onRefresh: _load,
                      child: ListView.builder(
                        padding: const EdgeInsets.all(16),
                        itemCount: visibleItems.length,
                        itemBuilder: (_, i) {
                          final item = visibleItems[i];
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
                                  if (r.customerPhone != null) ...[
                                    const SizedBox(height: 4),
                                    Text('Customer: ${r.customerName ?? ''} ${r.customerPhone}'),
                                    Wrap(
                                      spacing: 8,
                                      children: [
                                        TextButton.icon(
                                          onPressed: () => _contactCustomer(r.customerPhone!),
                                          icon: const Icon(Icons.call_outlined),
                                          label: const Text('Call customer'),
                                        ),
                                        TextButton.icon(
                                          onPressed: () => _contactCustomer(r.customerPhone!, whatsapp: true),
                                          icon: const Icon(Icons.chat_outlined),
                                          label: const Text('WhatsApp'),
                                        ),
                                      ],
                                    ),
                                  ],
                                  Text(r.description),
                                  if (a.outcome == 'OFFERED') ...[
                                    const SizedBox(height: 6),
                                    Text(
                                      'Time remaining: ${(_remainingSeconds(a) ~/ 60)}:${(_remainingSeconds(a) % 60).toString().padLeft(2, '0')}',
                                      style: const TextStyle(fontWeight: FontWeight.w600),
                                    ),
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
                                        if (r.status == 'ACCEPTED' || r.status == 'ON_THE_WAY')
                                          OutlinedButton(
                                            onPressed: _busy ? null : () => _promptRelease(r.id),
                                            child: const Text('Release Job'),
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
