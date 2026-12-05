import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return const Scaffold(
      backgroundColor: RoadResQColors.navy,
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.car_repair, size: 64, color: RoadResQColors.amber),
            SizedBox(height: 16),
            Text(
              'RoadResQ',
              style: TextStyle(
                color: Colors.white,
                fontSize: 28,
                fontWeight: FontWeight.bold,
              ),
            ),
            SizedBox(height: 6),
            Text(
              'v0.1.0 • Roadside Assistance Coordination',
              style: TextStyle(color: Colors.white70, fontSize: 13),
            ),
            SizedBox(height: 24),
            CircularProgressIndicator(color: RoadResQColors.amber),
          ],
        ),
      ),
    );
  }
}
