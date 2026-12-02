import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:watch_builder/core/network/api_client.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/core/widgets/catalog_widgets.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/models/catalog_models.dart';
import 'package:watch_builder/shared/providers/providers.dart';

class WatchSearchScreen extends ConsumerStatefulWidget {
  const WatchSearchScreen({super.key});

  @override
  ConsumerState<WatchSearchScreen> createState() => _WatchSearchScreenState();
}

class _WatchSearchScreenState extends ConsumerState<WatchSearchScreen> {
  late final TextEditingController _controller;
  late final FocusNode _focusNode;

  @override
  void initState() {
    super.initState();
    _controller = TextEditingController();
    _focusNode = FocusNode();
  }

  @override
  void dispose() {
    _controller.dispose();
    _focusNode.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final state = ref.watch(watchSearchControllerProvider);
    final controller = ref.read(watchSearchControllerProvider.notifier);
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.searchWatches)),
      body: GestureDetector(
        behavior: HitTestBehavior.translucent,
        onTap: () {
          _focusNode.unfocus();
          controller.dismissSuggestions();
        },
        child: Column(
          children: [
            Padding(
              padding: const EdgeInsets.fromLTRB(
                AppSpacing.md,
                AppSpacing.xs,
                AppSpacing.md,
                AppSpacing.sm,
              ),
              child: TextField(
                key: const ValueKey('watch-search-field'),
                controller: _controller,
                focusNode: _focusNode,
                textInputAction: TextInputAction.search,
                onTap: controller.showCurrentSuggestions,
                onChanged: controller.queryChanged,
                onSubmitted: controller.submit,
                decoration: InputDecoration(
                  prefixIcon: const Icon(Icons.search),
                  hintText: l10n.watchSearchHint,
                  suffixIcon: _controller.text.isEmpty
                      ? null
                      : IconButton(
                          key: const ValueKey('watch-search-clear'),
                          onPressed: () {
                            _controller.clear();
                            controller.clear();
                            setState(() {});
                          },
                          icon: const Icon(Icons.close),
                        ),
                ),
              ),
            ),
            Expanded(
              child: state.showSuggestions
                  ? Align(
                      alignment: Alignment.topCenter,
                      child: _SuggestionPanel(
                        state: state,
                        onRetry: () => controller.queryChanged(state.query),
                        onSelected: (suggestion) => _openWatch(
                          context,
                          controller,
                          suggestion.id,
                          source: 'AUTOCOMPLETE',
                        ),
                      ),
                    )
                  : _SearchBody(state: state, onRetry: controller.submit),
            ),
          ],
        ),
      ),
    );
  }

  Future<void> _openWatch(
    BuildContext context,
    WatchSearchController controller,
    int watchId, {
    String source = 'SEARCH',
  }) async {
    await controller.recordSelection(watchId, source: source);
    if (context.mounted) context.push('/watches/$watchId');
  }
}

class _SuggestionPanel extends StatelessWidget {
  const _SuggestionPanel({
    required this.state,
    required this.onRetry,
    required this.onSelected,
  });

  final WatchSearchState state;
  final VoidCallback onRetry;
  final ValueChanged<WatchSuggestionModel> onSelected;

  @override
  Widget build(BuildContext context) => Container(
    key: const ValueKey('watch-autocomplete-dropdown'),
    constraints: const BoxConstraints(maxHeight: 360),
    margin: const EdgeInsets.symmetric(horizontal: AppSpacing.md),
    child: Material(
      color: Theme.of(context).colorScheme.surface,
      elevation: 7,
      shadowColor: const Color(0x18000000),
      shape: RoundedRectangleBorder(
        side: const BorderSide(color: Color(0xFFE1DDD5)),
        borderRadius: BorderRadius.circular(AppRadius.md),
      ),
      clipBehavior: Clip.antiAlias,
      child: switch (state.phase) {
        WatchSearchPhase.loading => const Padding(
          padding: EdgeInsets.all(AppSpacing.md),
          child: LinearProgressIndicator(key: ValueKey('watch-search-loading')),
        ),
        WatchSearchPhase.error || WatchSearchPhase.timeout => Padding(
          padding: const EdgeInsets.all(AppSpacing.md),
          child: _SearchFailure(
            timeout: state.phase == WatchSearchPhase.timeout,
            error: state.error,
            onRetry: onRetry,
            compact: true,
          ),
        ),
        WatchSearchPhase.empty => Padding(
          padding: const EdgeInsets.all(AppSpacing.md),
          child: Text(context.l10n.noWatchesFound),
        ),
        _ => ListView.separated(
          key: const ValueKey('watch-suggestion-list'),
          shrinkWrap: true,
          padding: const EdgeInsets.symmetric(vertical: AppSpacing.xs),
          itemCount: state.suggestions.length,
          separatorBuilder: (_, _) => const Divider(height: 1),
          itemBuilder: (context, index) {
            final item = state.suggestions[index];
            return ListTile(
              key: ValueKey('watch-suggestion-${item.id}'),
              leading: item.thumbnailUrl == null
                  ? BrandMark(
                      brandName: item.brand,
                      logoUrl: item.brandLogoUrl,
                      width: 52,
                      height: 52,
                    )
                  : WatchImage(imageUrl: item.thumbnailUrl, size: 52),
              title: Text(
                item.brand.toUpperCase(),
                style: Theme.of(context).textTheme.labelSmall?.copyWith(
                  color: AppColors.steel,
                  letterSpacing: 1,
                ),
              ),
              subtitle: Text('${item.modelName}\n${item.reference}'),
              isThreeLine: true,
              trailing: item.status == 'SAMPLE'
                  ? const CompatibilityBadge('SAMPLE')
                  : const Icon(Icons.chevron_right),
              onTap: () => onSelected(item),
            );
          },
        ),
      },
    ),
  );
}

class _SearchBody extends ConsumerWidget {
  const _SearchBody({required this.state, required this.onRetry});
  final WatchSearchState state;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    if (state.showSuggestions || state.phase == WatchSearchPhase.idle) {
      return const _RecentSearches();
    }
    return switch (state.phase) {
      WatchSearchPhase.loading => const LoadingList(
        key: ValueKey('watch-search-loading'),
      ),
      WatchSearchPhase.error || WatchSearchPhase.timeout => _SearchFailure(
        timeout: state.phase == WatchSearchPhase.timeout,
        error: state.error,
        onRetry: onRetry,
      ),
      WatchSearchPhase.empty => EmptyView(
        key: const ValueKey('watch-search-empty'),
        title: context.l10n.noWatchesFound,
        message: context.l10n.noWatchesFoundMessage,
      ),
      WatchSearchPhase.success => ListView.separated(
        key: const ValueKey('watch-search-results'),
        padding: const EdgeInsets.all(AppSpacing.md),
        itemCount: state.results.length,
        separatorBuilder: (_, _) => const SizedBox(height: AppSpacing.mdSm),
        itemBuilder: (context, index) {
          final watch = state.results[index];
          final saved = ref.watch(myWatchesProvider).contains(watch.id);
          return WatchCard(
            watch: watch,
            onTap: () async {
              await ref
                  .read(watchSearchControllerProvider.notifier)
                  .recordSelection(watch.id);
              if (context.mounted) context.push('/watches/${watch.id}');
            },
            trailing: IconButton(
              tooltip: saved ? context.l10n.removeWatch : context.l10n.addWatch,
              onPressed: () =>
                  ref.read(myWatchesProvider.notifier).toggle(watch.id),
              icon: Icon(saved ? Icons.bookmark : Icons.bookmark_add_outlined),
            ),
          );
        },
      ),
      _ => const _RecentSearches(),
    };
  }
}

class _RecentSearches extends ConsumerWidget {
  const _RecentSearches();

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final ids = ref.watch(recentWatchesProvider);
    if (ids.isEmpty) {
      return EmptyView(
        title: context.l10n.searchByReference,
        message: context.l10n.modelAutocompleteHint,
      );
    }
    return ListView(
      padding: const EdgeInsets.all(AppSpacing.md),
      children: [
        AppSectionHeader(context.l10n.recentSearches),
        const SizedBox(height: AppSpacing.sm),
        ...ids.map((id) => _RecentWatchTile(watchId: id)),
      ],
    );
  }
}

class _RecentWatchTile extends ConsumerWidget {
  const _RecentWatchTile({required this.watchId});
  final int watchId;

  @override
  Widget build(BuildContext context, WidgetRef ref) => ref
      .watch(watchDetailProvider(watchId))
      .when(
        loading: () => const LoadingSkeleton(height: 76),
        error: (_, _) => const SizedBox.shrink(),
        data: (watch) => ListTile(
          leading: WatchVisual(watch: watch, size: 52),
          title: Text(
            '${watch.brand.localizedName(Localizations.localeOf(context))} ${watch.modelName}',
          ),
          subtitle: Text(watch.reference),
          trailing: const Icon(Icons.chevron_right),
          onTap: () => context.push('/watches/${watch.id}'),
        ),
      );
}

class _SearchFailure extends StatelessWidget {
  const _SearchFailure({
    required this.timeout,
    required this.onRetry,
    this.error,
    this.compact = false,
  });
  final bool timeout;
  final VoidCallback onRetry;
  final Object? error;
  final bool compact;

  @override
  Widget build(BuildContext context) {
    final apiError = error is ApiException ? error as ApiException : null;
    final connection = apiError?.kind == ApiExceptionKind.connection;
    return Center(
      key: ValueKey(timeout ? 'watch-search-timeout' : 'watch-search-error'),
      child: Padding(
        padding: EdgeInsets.all(compact ? AppSpacing.sm : AppSpacing.xl),
        child: SingleChildScrollView(
          child: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              if (!compact)
                const Icon(
                  Icons.search_off_outlined,
                  size: 48,
                  color: AppColors.steel,
                ),
              Text(
                timeout
                    ? context.l10n.searchTimeoutMessage
                    : connection
                    ? context.l10n.connectionError
                    : context.l10n.watchSearchFailed,
                textAlign: TextAlign.center,
              ),
              const SizedBox(height: AppSpacing.sm),
              FilledButton.tonal(
                onPressed: onRetry,
                child: Text(context.l10n.retry),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
