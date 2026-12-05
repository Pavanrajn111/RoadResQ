import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:roadresq_mobile/core/theme/app_theme.dart';
import 'package:roadresq_mobile/core/ui/status_labels.dart';
import 'package:roadresq_mobile/widgets/request_timeline.dart';
import 'package:roadresq_mobile/widgets/shared_states.dart';

void main() {
  test('Light and dark themes use RoadResQ brand palette', () {
    final light = buildRoadResQTheme();
    final dark = buildRoadResQDarkTheme();

    expect(light.brightness, Brightness.light);
    expect(light.colorScheme.primary, RoadResQColors.navy);
    expect(light.colorScheme.secondary, RoadResQColors.amber);

    expect(dark.brightness, Brightness.dark);
    expect(dark.colorScheme.secondary, RoadResQColors.amber);
  });

  test('StatusLabels provides friendly label and icon for all lifecycle states', () {
    for (final status in ['PENDING', 'ACCEPTED', 'ON_THE_WAY', 'WORK_STARTED', 'COMPLETED', 'CANCELLED']) {
      final meta = StatusLabels.of(status);
      expect(meta.label.isNotEmpty, true);
      expect(meta.nextActionHint.isNotEmpty, true);
    }
    expect(StatusLabels.of('ON_THE_WAY').label, 'Provider is on the way');
  });

  testWidgets('RequestTimeline renders 5 steps for active request and cancelled card for CANCELLED', (tester) async {
    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(body: RequestTimeline(currentStatus: 'ON_THE_WAY')),
      ),
    );
    expect(find.text('Request Progress'), findsOneWidget);
    expect(find.text('Request submitted'), findsOneWidget);
    expect(find.text('Provider is on the way'), findsOneWidget);
    expect(find.text('Service completed'), findsOneWidget);

    await tester.pumpWidget(
      const MaterialApp(
        home: Scaffold(body: RequestTimeline(currentStatus: 'CANCELLED')),
      ),
    );
    expect(find.text('Request cancelled'), findsOneWidget);
  });

  testWidgets('EmptyStateView and ErrorRetryView trigger action callbacks', (tester) async {
    var retried = false;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: ErrorRetryView(
            message: 'Network failure',
            onRetry: () => retried = true,
          ),
        ),
      ),
    );
    expect(find.text('Network failure'), findsOneWidget);
    await tester.tap(find.text('Retry'));
    expect(retried, true);

    var acted = false;
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(
          body: EmptyStateView(
            icon: Icons.directions_car,
            title: 'No vehicles',
            message: 'Add a vehicle first.',
            actionLabel: 'Add Vehicle',
            onAction: () => acted = true,
          ),
        ),
      ),
    );
    expect(find.text('No vehicles'), findsOneWidget);
    await tester.tap(find.text('Add Vehicle'));
    expect(acted, true);
  });
}
