import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:watch_builder/app/app_shell.dart';
import 'package:watch_builder/features/home/presentation/home_screen.dart';
import 'package:watch_builder/features/my_watches/presentation/my_watches_screen.dart';
import 'package:watch_builder/features/part_detail/presentation/part_detail_screen.dart';
import 'package:watch_builder/features/parts/presentation/part_categories_screen.dart';
import 'package:watch_builder/features/marketplace/marketplace_screen.dart';
import 'package:watch_builder/features/settings/presentation/settings_screen.dart';
import 'package:watch_builder/features/watch_detail/presentation/watch_detail_screen.dart';
import 'package:watch_builder/features/watch_search/presentation/watch_search_screen.dart';

final rootNavigatorKey = GlobalKey<NavigatorState>();

final appRouter = GoRouter(
  navigatorKey: rootNavigatorKey,
  initialLocation: '/home',
  routes: [
    StatefulShellRoute.indexedStack(
      builder: (context, state, navigationShell) =>
          AppShell(navigationShell: navigationShell),
      branches: [
        StatefulShellBranch(
          routes: [
            GoRoute(path: '/home', builder: (_, _) => const HomeScreen()),
          ],
        ),
        StatefulShellBranch(
          routes: [
            GoRoute(
              path: '/search',
              builder: (_, _) => const WatchSearchScreen(),
            ),
          ],
        ),
        StatefulShellBranch(
          routes: [
            GoRoute(
              path: '/my-watches',
              builder: (_, _) => const MyWatchesScreen(),
            ),
          ],
        ),
        StatefulShellBranch(
          routes: [
            GoRoute(
              path: '/settings',
              builder: (_, _) => const SettingsScreen(),
            ),
          ],
        ),
      ],
    ),
    GoRoute(
      parentNavigatorKey: rootNavigatorKey,
      path: '/watches/:watchId',
      builder: (_, state) => WatchDetailScreen(
        watchId: int.parse(state.pathParameters['watchId']!),
      ),
      routes: [
        GoRoute(
          path: 'parts',
          builder: (_, state) => PartCategoriesScreen(
            watchId: int.parse(state.pathParameters['watchId']!),
          ),
          routes: [
            GoRoute(
              path: ':category',
              builder: (_, state) => PartResultsScreen(
                watchId: int.parse(state.pathParameters['watchId']!),
                category: state.pathParameters['category']!,
              ),
              routes: [
                GoRoute(
                  path: ':partId',
                  builder: (_, state) => PartDetailScreen(
                    partId: int.parse(state.pathParameters['partId']!),
                    watchId: int.parse(state.pathParameters['watchId']!),
                  ),
                ),
              ],
            ),
          ],
        ),
      ],
    ),
  ],
);
