import 'package:flutter_test/flutter_test.dart';
import 'package:watch_builder/core/config/app_config.dart';

void main() {
  test('development has a physical-device adb reverse fallback URL', () {
    expect(
      AppConfig.resolveApiBaseUrl(
        environmentValue: 'development',
        apiBaseUrl: '',
      ),
      'http://127.0.0.1:8001/api/v1',
    );
  });

  test('staging and production require public HTTPS', () {
    for (final environment in ['staging', 'production']) {
      expect(
        () => AppConfig.resolveApiBaseUrl(
          environmentValue: environment,
          apiBaseUrl: 'http://127.0.0.1:8001/api/v1',
        ),
        throwsStateError,
      );
      expect(
        AppConfig.resolveApiBaseUrl(
          environmentValue: environment,
          apiBaseUrl: 'https://api.watchbuilder.example/api/v1/',
        ),
        'https://api.watchbuilder.example/api/v1',
      );
    }
  });

  test('production cannot silently build without API_BASE_URL', () {
    expect(
      () => AppConfig.resolveApiBaseUrl(
        environmentValue: 'production',
        apiBaseUrl: '',
      ),
      throwsStateError,
    );
  });
}
