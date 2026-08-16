class AppConstants {
  AppConstants._();

  static const String appName = 'Nizam-e-Qanoon';
  static const String appNameUrdu = 'نظام قانون';
  static const String appTagline = "Pakistan's First Intelligent Legal Infrastructure";

  // API Base URL — change to your deployed backend URL in production
  // For Android emulator testing: use http://10.0.2.2:8000
  // For Windows desktop / Chrome: use http://localhost:8000
  static const String apiBaseUrl = 'http://localhost:8000/api/v1';
  static const Duration apiTimeout = Duration(seconds: 60);

  // Official government portal URLs (hardcoded, never AI-generated)
  static const Map<String, String> officialPortals = {
    'Pakistan Citizen Portal': 'https://citizenportal.gov.pk',
    'NADRA': 'https://nadra.gov.pk',
    'FBR': 'https://fbr.gov.pk',
    'SECP': 'https://secp.gov.pk',
    'Supreme Court': 'https://www.supremecourt.gov.pk',
    'Pakistan Code': 'https://www.pakistancode.gov.pk',
    'Punjab Land Records': 'https://plra.punjab.gov.pk',
    'Lahore High Court': 'https://lhc.gov.pk',
    'Sindh High Court': 'https://shc.gov.pk',
    'Peshawar High Court': 'https://peshawarhighcourt.gov.pk',
  };

  // Categories
  static const List<String> statuteCategories = [
    'All',
    'Constitutional',
    'Criminal',
    'Civil',
    'Family',
    'Property',
    'Labour',
    'Commercial',
    'Tax',
    'Administrative',
    'Environmental',
  ];

  // Languages
  static const String english = 'en';
  static const String urdu = 'ur';

  // Local DB
  static const String localDbName = 'nizam_offline.db';
  static const int localDbVersion = 1;

  // Storage keys
  static const String keyAccessToken = 'access_token';
  static const String keyRefreshToken = 'refresh_token';
  static const String keyPreferredLanguage = 'preferred_language';
  static const String keyAnonymousMode = 'anonymous_mode';
  static const String keyDarkMode = 'dark_mode';
}
