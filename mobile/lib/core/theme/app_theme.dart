import 'package:flutter/material.dart';

class RoadResQColors {
  static const navy = Color(0xFF0B1F3A);
  static const darkNavySurface = Color(0xFF142D4C);
  static const amber = Color(0xFFFF9F1C);
  static const amberHover = Color(0xFFE68A0A);
  static const background = Color(0xFFF6F8FB);
  static const darkBackground = Color(0xFF081322);
  static const darkSurface = Color(0xFF142D4C);
  static const darkCard = Color(0xFF132238);
  static const lightBorder = Color(0xFFD8E0EB);
  static const darkBorder = Color(0xFF253C5C);
  static const success = Color(0xFF198754);
  static const info = Color(0xFF0D6EFD);
  static const warning = Color(0xFFFF9F1C);
  static const neutral = Color(0xFF6C757D);
  static const danger = Color(0xFFDC3545);
}

ThemeData buildRoadResQTheme() {
  return ThemeData(
    useMaterial3: true,
    brightness: Brightness.light,
    scaffoldBackgroundColor: RoadResQColors.background,
    colorScheme: ColorScheme.fromSeed(
      seedColor: RoadResQColors.navy,
      brightness: Brightness.light,
      primary: RoadResQColors.navy,
      secondary: RoadResQColors.amber,
      surface: Colors.white,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: RoadResQColors.navy,
      foregroundColor: Colors.white,
      centerTitle: false,
      elevation: 0,
    ),
    cardTheme: CardThemeData(
      color: Colors.white,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: RoadResQColors.lightBorder),
      ),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        backgroundColor: RoadResQColors.amber,
        foregroundColor: RoadResQColors.navy,
        minimumSize: const Size(double.infinity, 48),
        textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(48, 48),
        side: const BorderSide(color: RoadResQColors.lightBorder),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: Colors.white,
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: RoadResQColors.lightBorder),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: RoadResQColors.amber, width: 2),
      ),
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
    ),
    navigationBarTheme: const NavigationBarThemeData(
      backgroundColor: Colors.white,
      indicatorColor: Color(0x33FF9F1C),
      labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
    ),
  );
}

ThemeData buildRoadResQDarkTheme() {
  return ThemeData(
    useMaterial3: true,
    brightness: Brightness.dark,
    scaffoldBackgroundColor: RoadResQColors.darkBackground,
    colorScheme: ColorScheme.fromSeed(
      seedColor: RoadResQColors.navy,
      brightness: Brightness.dark,
      primary: RoadResQColors.amber,
      secondary: RoadResQColors.amber,
      surface: RoadResQColors.darkSurface,
    ),
    appBarTheme: const AppBarTheme(
      backgroundColor: RoadResQColors.navy,
      foregroundColor: Colors.white,
      centerTitle: false,
      elevation: 0,
    ),
    cardTheme: CardThemeData(
      color: RoadResQColors.darkCard,
      elevation: 0,
      shape: RoundedRectangleBorder(
        borderRadius: BorderRadius.circular(14),
        side: const BorderSide(color: RoadResQColors.darkBorder),
      ),
    ),
    elevatedButtonTheme: ElevatedButtonThemeData(
      style: ElevatedButton.styleFrom(
        backgroundColor: RoadResQColors.amber,
        foregroundColor: RoadResQColors.navy,
        minimumSize: const Size(double.infinity, 48),
        textStyle: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        minimumSize: const Size(48, 48),
        side: const BorderSide(color: RoadResQColors.darkBorder),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
      ),
    ),
    inputDecorationTheme: InputDecorationTheme(
      filled: true,
      fillColor: RoadResQColors.darkCard,
      enabledBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: RoadResQColors.darkBorder),
      ),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(12),
        borderSide: const BorderSide(color: RoadResQColors.amber, width: 2),
      ),
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(12)),
    ),
    navigationBarTheme: const NavigationBarThemeData(
      backgroundColor: RoadResQColors.darkCard,
      indicatorColor: Color(0x33FF9F1C),
      labelBehavior: NavigationDestinationLabelBehavior.alwaysShow,
    ),
  );
}
