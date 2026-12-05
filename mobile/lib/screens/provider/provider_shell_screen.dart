import 'package:flutter/material.dart';

import '../../models/auth_models.dart';
import '../profile_screen.dart';
import 'provider_home_screen.dart';
import 'provider_requests_screen.dart';
import 'provider_services_areas_screen.dart';

class ProviderShellScreen extends StatefulWidget {
  final UserModel user;

  const ProviderShellScreen({super.key, required this.user});

  @override
  State<ProviderShellScreen> createState() => _ProviderShellScreenState();
}

class _ProviderShellScreenState extends State<ProviderShellScreen> {
  int _index = 0;

  @override
  Widget build(BuildContext context) {
    final pages = [
      ProviderHomeScreen(user: widget.user),
      const ProviderRequestsScreen(),
      const ProviderServicesAreasScreen(),
      ProfileScreen(user: widget.user),
    ];

    return Scaffold(
      body: IndexedStack(index: _index, children: pages),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(
            icon: Icon(Icons.dashboard_outlined),
            selectedIcon: Icon(Icons.dashboard),
            label: 'Home',
          ),
          NavigationDestination(
            icon: Icon(Icons.assignment_outlined),
            selectedIcon: Icon(Icons.assignment),
            label: 'Requests',
          ),
          NavigationDestination(
            icon: Icon(Icons.build_outlined),
            selectedIcon: Icon(Icons.build),
            label: 'Services',
          ),
          NavigationDestination(
            icon: Icon(Icons.person_outline),
            selectedIcon: Icon(Icons.person),
            label: 'Profile',
          ),
        ],
      ),
    );
  }
}
