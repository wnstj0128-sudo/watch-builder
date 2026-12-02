import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:watch_builder/shared/repositories/catalog_repositories.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('local repository saves and restores watch ids', () async {
    SharedPreferences.setMockInitialValues({});
    final preferences = await SharedPreferences.getInstance();
    final repository = LocalMyWatchesRepository(preferences);
    await repository.save({7, 9});
    expect(repository.load(), {7, 9});
  });
}
