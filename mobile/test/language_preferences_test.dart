import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:watch_builder/core/localization/locale_controller.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('language defaults to system and persists explicit selection', () async {
    SharedPreferences.setMockInitialValues({});
    final preferences = await SharedPreferences.getInstance();
    final repository = LanguagePreferences(preferences);

    expect(repository.load(), AppLanguage.system);
    await repository.save(AppLanguage.en);
    expect(repository.load(), AppLanguage.en);
    await repository.save(AppLanguage.ko);
    expect(repository.load(), AppLanguage.ko);
    await repository.save(AppLanguage.system);
    expect(repository.load(), AppLanguage.system);
  });
}
