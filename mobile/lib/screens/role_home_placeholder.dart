import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../models/auth_models.dart';
import '../providers/app_providers.dart';

class RoleHomePlaceholder extends ConsumerWidget {
  final UserModel user;

  const RoleHomePlaceholder({super.key, required this.user});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: Text('RoadResQ — ${user.role}'),
        actions: [
          IconButton(
            tooltip: 'Sign Out',
            icon: const Icon(Icons.logout),
            onPressed: () => ref.read(authStateProvider.notifier).logout(),
          ),
        ],
      ),
      body: Padding(
        padding: const EdgeInsets.all(20),
        child: Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              mainAxisSize: MainAxisSize.min,
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Welcome, ${user.name}', style: Theme.of(context).textTheme.titleLarge),
                const SizedBox(height: 8),
                Text('Email: ${user.email}'),
                Text('Role: ${user.role}'),
                const SizedBox(height: 12),
                const Text(
                  'Stage 7 authenticated session is active. '
                  'Customer and Provider workflows will be added in Stage 8.',
                ),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
