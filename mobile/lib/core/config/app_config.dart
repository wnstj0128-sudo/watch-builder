enum AppEnvironment { development, staging, production }

abstract final class AppConfig {
  static const _environmentValue = String.fromEnvironment(
    'APP_ENV',
    defaultValue: 'development',
  );
  static const _apiBaseUrlValue = String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: '',
  );

  static AppEnvironment get environment => parseEnvironment(_environmentValue);

  static String get apiBaseUrl => resolveApiBaseUrl(
    environmentValue: _environmentValue,
    apiBaseUrl: _apiBaseUrlValue,
  );

  static AppEnvironment parseEnvironment(String value) => switch (value) {
    'development' => AppEnvironment.development,
    'staging' => AppEnvironment.staging,
    'production' => AppEnvironment.production,
    _ => throw StateError('Unsupported APP_ENV: $value'),
  };

  static String resolveApiBaseUrl({
    required String environmentValue,
    required String apiBaseUrl,
  }) {
    final environment = parseEnvironment(environmentValue);
    final resolved = apiBaseUrl.trim().isEmpty
        ? environment == AppEnvironment.development
              ? 'http://127.0.0.1:8001/api/v1'
              : ''
        : apiBaseUrl.trim();
    final uri = Uri.tryParse(resolved);
    if (uri == null || !uri.hasScheme || uri.host.isEmpty) {
      throw StateError('API_BASE_URL is required for $environmentValue');
    }
    if (environment != AppEnvironment.development) {
      final loopback =
          uri.host == 'localhost' ||
          uri.host == '127.0.0.1' ||
          uri.host == '::1' ||
          uri.host == '10.0.2.2';
      if (uri.scheme != 'https' || loopback) {
        throw StateError(
          '$environmentValue API_BASE_URL must be a public HTTPS URL',
        );
      }
    }
    return resolved.replaceFirst(RegExp(r'/+$'), '');
  }

  static void validate() {
    apiBaseUrl;
  }
}
