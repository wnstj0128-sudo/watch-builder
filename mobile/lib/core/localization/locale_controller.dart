import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';

enum AppLanguage { system, ko, en }

extension AppLanguageLocale on AppLanguage {
  Locale? get locale => switch (this) {
    AppLanguage.system => null,
    AppLanguage.ko => const Locale('ko'),
    AppLanguage.en => const Locale('en'),
  };
}

class LanguagePreferences {
  const LanguagePreferences(this._preferences);

  static const _key = 'app_language_v1';
  final SharedPreferences _preferences;

  AppLanguage load() {
    final stored = _preferences.getString(_key);
    return AppLanguage.values.firstWhere(
      (language) => language.name == stored,
      orElse: () => AppLanguage.system,
    );
  }

  Future<void> save(AppLanguage language) =>
      _preferences.setString(_key, language.name);
}
