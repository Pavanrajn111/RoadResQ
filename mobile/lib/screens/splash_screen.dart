import 'package:flutter/material.dart';

import '../core/theme/app_theme.dart';

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: RoadResQColors.navy,
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Container(
              width: 84,
              height: 84,
              decoration: BoxDecoration(
                color: RoadResQColors.amber,
                shape: BoxShape.circle,
                boxShadow: [
                  BoxShadow(
                    color: RoadResQColors.amber.withValues(alpha: 0.35),
                    blurRadius: 24,
                    spreadRadius: 2,
                  ),
                ],
              ),
              child: const Icon(Icons.shield_outlined, size: 44, color: RoadResQColors.navy),
            ),
            const SizedBox(height: 20),
            const Text(
              'RoadResQ',
              style: TextStyle(
                color: Colors.white,
                fontSize: 30,
                fontWeight: FontWeight.bold,
                letterSpacing: -0.5,
              ),
            ),
            const SizedBox(height: 6),
            const Text(
              'Calm in a Crisis • Roadside Assistance',
              style: TextStyle(color: Colors.white70, fontSize: 13),
            ),
            const SizedBox(height: 28),
            const CircularProgressIndicator(color: RoadResQColors.amber),
          ],
        ),
      ),
    );
  }
}
