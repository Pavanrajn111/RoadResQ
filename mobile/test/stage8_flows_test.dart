import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:roadresq_mobile/widgets/status_badge.dart';

void main() {
  testWidgets('StatusBadge renders both text and icon for status states', (tester) async {
    for (final status in ['PENDING', 'ACCEPTED', 'ON_THE_WAY', 'WORK_STARTED', 'COMPLETED', 'CANCELLED']) {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(body: StatusBadge(status: status)),
        ),
      );
      expect(find.text(status), findsOneWidget);
      expect(find.byType(Icon), findsOneWidget);
    }
  });
}
