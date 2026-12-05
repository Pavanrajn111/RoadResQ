import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'core/theme/app_theme.dart';
import 'providers/app_providers.dart';
import 'router/app_router.dart';

void main() {
  runApp(const ProviderScope(child: RoadResQApp()));
}

class RoadResQApp extends ConsumerWidget {
  const RoadResQApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final router = ref.watch(routerProvider);
    final themeMode = ref.watch(themeModeProvider);
    return MaterialApp.router(
      title: 'RoadResQ',
      theme: buildRoadResQTheme(),
      darkTheme: buildRoadResQDarkTheme(),
      themeMode: themeMode,
      routerConfig: router,
      debugShowCheckedModeBanner: false,
    );
  }
}
