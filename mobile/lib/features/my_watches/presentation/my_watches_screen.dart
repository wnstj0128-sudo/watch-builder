import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/core/widgets/catalog_widgets.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/providers/providers.dart';

class MyWatchesScreen extends ConsumerWidget {
  const MyWatchesScreen({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final ids = ref.watch(myWatchesProvider).toList()..sort();
    final l10n = context.l10n;
    return Scaffold(
      appBar: AppBar(title: Text(l10n.myWatches)),
      body: ids.isEmpty
          ? EmptyView(
              title: l10n.noWatchesAdded,
              message: l10n.addYourFirstWatch,
              action: FilledButton.icon(
                onPressed: () => context.go('/search'),
                icon: const Icon(Icons.add),
                label: Text(l10n.addAWatch),
              ),
            )
          : ListView.separated(
              padding: const EdgeInsets.all(AppSpacing.md),
              itemCount: ids.length,
              separatorBuilder: (_, _) =>
                  const SizedBox(height: AppSpacing.mdSm),
              itemBuilder: (_, index) => _SavedWatch(watchId: ids[index]),
            ),
    );
  }
}

class _SavedWatch extends ConsumerWidget {
  const _SavedWatch({required this.watchId});

  final int watchId;

  @override
  Widget build(BuildContext context, WidgetRef ref) => ref
      .watch(watchDetailProvider(watchId))
      .when(
        loading: () => const LoadingSkeleton(height: 160),
        error: (error, _) => SizedBox(
          height: 180,
          child: ErrorView(
            error: error,
            onRetry: () => ref.invalidate(watchDetailProvider(watchId)),
          ),
        ),
        data: (watch) => WatchCard(
          watch: watch,
          onTap: () => context.push('/watches/$watchId'),
          trailing: IconButton(
            tooltip: context.l10n.removeWatch,
            onPressed: () =>
                ref.read(myWatchesProvider.notifier).toggle(watchId),
            icon: const Icon(Icons.bookmark_remove_outlined),
          ),
          quickActionLabel: context.l10n.findCompatibleParts,
          onQuickAction: () {
            ref.read(currentWatchProvider.notifier).select(watchId);
            context.push('/watches/$watchId/parts');
          },
        ),
      );
}
