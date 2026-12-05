import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/theme/app_theme.dart';
import 'router/app_router.dart';

void main() {
  runApp(const ProviderScope(child: RoadResQApp()));
}

class RoadResQApp extends ConsumerWidget {
  const RoadResQApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(routerProvider);
    return MaterialApp.router(
      title: 'RoadResQ',
      theme: buildRoadResQTheme(),
      routerConfig: router,
      debugShowCheckedModeBanner: false,
    );
  }
}
