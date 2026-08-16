import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../../core/constants/app_constants.dart';

final localeProvider = StateNotifierProvider<LocaleNotifier, Locale>((ref) {
  return LocaleNotifier();
});

class LocaleNotifier extends StateNotifier<Locale> {
  LocaleNotifier() : super(const Locale('en', 'US')) {
    _loadLocale();
  }

  Future<void> _loadLocale() async {
    final prefs = await SharedPreferences.getInstance();
    final lang = prefs.getString(AppConstants.keyPreferredLanguage) ?? 'en';
    state = lang == 'ur' ? const Locale('ur', 'PK') : const Locale('en', 'US');
  }

  Future<void> setLanguage(String lang) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(AppConstants.keyPreferredLanguage, lang);
    state = lang == 'ur' ? const Locale('ur', 'PK') : const Locale('en', 'US');
  }

  String get currentLanguageCode => state.languageCode;
  bool get isUrdu => state.languageCode == 'ur';
}

final anonymousModeProvider = StateNotifierProvider<AnonymousModeNotifier, bool>((ref) {
  return AnonymousModeNotifier();
});

class AnonymousModeNotifier extends StateNotifier<bool> {
  AnonymousModeNotifier() : super(false) {
    _load();
  }

  Future<void> _load() async {
    final prefs = await SharedPreferences.getInstance();
    state = prefs.getBool(AppConstants.keyAnonymousMode) ?? false;
  }

  Future<void> toggle() async {
    final prefs = await SharedPreferences.getInstance();
    state = !state;
    await prefs.setBool(AppConstants.keyAnonymousMode, state);
  }
}
