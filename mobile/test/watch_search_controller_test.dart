import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:watch_builder/core/network/api_client.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/providers/providers.dart';
import 'package:watch_builder/shared/repositories/catalog_repositories.dart';

WatchModel _watch(int id, String model) => WatchModel.fromJson({
  'id': id,
  'brand': {'id': 1, 'name': 'SEIKO'},
  'model_name': model,
  'reference_number': model,
  'verification_status': 'SAMPLE',
  'specification': <String, dynamic>{},
});

WatchSuggestionModel _suggestion(int id, String model) => WatchSuggestionModel(
  id: id,
  brand: 'SEIKO',
  modelName: model,
  reference: model,
  status: 'SAMPLE',
);

class _FakeWatchRepository implements WatchCatalogRepository {
  _FakeWatchRepository({this.onSearch, this.onAutocomplete});

  final Future<List<WatchModel>> Function(String, CancelToken?)? onSearch;
  final Future<List<WatchSuggestionModel>> Function(String, CancelToken?)?
  onAutocomplete;

  @override
  Future<List<WatchSuggestionModel>> autocomplete(
    String query, {
    CancelToken? cancelToken,
  }) => onAutocomplete?.call(query, cancelToken) ?? Future.value([]);

  @override
  Future<WatchModel> detail(int watchId) => Future.value(_watch(watchId, 'W'));

  @override
  Future<List<WatchModel>> popular() => Future.value([]);

  @override
  Future<List<WatchModel>> search(String query, {CancelToken? cancelToken}) =>
      onSearch?.call(query, cancelToken) ?? Future.value([]);

  @override
  Future<void> trackSelection(int watchId, String source) async {}
}

Future<ProviderContainer> _container(_FakeWatchRepository repository) async {
  SharedPreferences.setMockInitialValues({});
  final preferences = await SharedPreferences.getInstance();
  return ProviderContainer(
    overrides: [
      sharedPreferencesProvider.overrideWithValue(preferences),
      watchRepositoryProvider.overrideWithValue(repository),
    ],
  );
}

void main() {
  test('submitted search always leaves loading on success and empty', () async {
    var empty = false;
    final container = await _container(
      _FakeWatchRepository(
        onSearch: (_, _) async => empty ? [] : [_watch(1, 'SKX007')],
      ),
    );
    addTearDown(container.dispose);
    final subscription = container.listen(
      watchSearchControllerProvider,
      (_, _) {},
      fireImmediately: true,
    );
    addTearDown(subscription.close);
    final controller = container.read(watchSearchControllerProvider.notifier);

    await controller.submit('SKX007');
    expect(
      container.read(watchSearchControllerProvider).phase,
      WatchSearchPhase.success,
    );

    empty = true;
    await controller.submit('NOPE');
    expect(
      container.read(watchSearchControllerProvider).phase,
      WatchSearchPhase.empty,
    );
  });

  test(
    'network failure and timeout become retryable terminal states',
    () async {
      Object failure = const ApiException(ApiExceptionKind.connection);
      final container = await _container(
        _FakeWatchRepository(onSearch: (_, _) => Future.error(failure)),
      );
      addTearDown(container.dispose);
      final subscription = container.listen(
        watchSearchControllerProvider,
        (_, _) {},
        fireImmediately: true,
      );
      addTearDown(subscription.close);
      final controller = container.read(watchSearchControllerProvider.notifier);

      await controller.submit('SKX007');
      expect(
        container.read(watchSearchControllerProvider).phase,
        WatchSearchPhase.error,
      );

      failure = const ApiException(ApiExceptionKind.timeout);
      await controller.submit('SKX007');
      expect(
        container.read(watchSearchControllerProvider).phase,
        WatchSearchPhase.timeout,
      );
    },
  );

  test(
    'a stale autocomplete response cannot overwrite the latest query',
    () async {
      final first = Completer<List<WatchSuggestionModel>>();
      final second = Completer<List<WatchSuggestionModel>>();
      final container = await _container(
        _FakeWatchRepository(
          onAutocomplete: (query, _) =>
              query == 'SK' ? first.future : second.future,
        ),
      );
      addTearDown(container.dispose);
      final subscription = container.listen(
        watchSearchControllerProvider,
        (_, _) {},
        fireImmediately: true,
      );
      addTearDown(subscription.close);
      final controller = container.read(watchSearchControllerProvider.notifier);

      controller.queryChanged('SK');
      await Future<void>.delayed(const Duration(milliseconds: 320));
      controller.queryChanged('SR');
      await Future<void>.delayed(const Duration(milliseconds: 320));
      second.complete([_suggestion(2, 'SRPD55')]);
      await Future<void>.delayed(Duration.zero);
      first.complete([_suggestion(1, 'SKX007')]);
      await Future<void>.delayed(Duration.zero);

      final state = container.read(watchSearchControllerProvider);
      expect(state.query, 'SR');
      expect(state.suggestions.single.modelName, 'SRPD55');
      expect(state.phase, WatchSearchPhase.success);
    },
  );

  test('one character stays idle and clearing cancels pending work', () async {
    var calls = 0;
    final container = await _container(
      _FakeWatchRepository(
        onAutocomplete: (_, _) async {
          calls++;
          return [_suggestion(1, 'SKX007')];
        },
      ),
    );
    addTearDown(container.dispose);
    final subscription = container.listen(
      watchSearchControllerProvider,
      (_, _) {},
      fireImmediately: true,
    );
    addTearDown(subscription.close);
    final controller = container.read(watchSearchControllerProvider.notifier);

    controller.queryChanged('S');
    expect(
      container.read(watchSearchControllerProvider).phase,
      WatchSearchPhase.idle,
    );
    controller.queryChanged('SK');
    controller.clear();
    await Future<void>.delayed(const Duration(milliseconds: 320));
    expect(calls, 0);
    expect(
      container.read(watchSearchControllerProvider).phase,
      WatchSearchPhase.idle,
    );
  });
}
