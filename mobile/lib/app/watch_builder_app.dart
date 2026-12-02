import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:watch_builder/app/router.dart';
import 'package:watch_builder/core/localization/locale_controller.dart';
import 'package:watch_builder/core/theme/app_theme.dart';
import 'package:watch_builder/l10n/l10n.dart';
import 'package:watch_builder/shared/providers/providers.dart';

class WatchBuilderApp extends ConsumerWidget {
  const WatchBuilderApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final language = ref.watch(appLanguageProvider);
    return MaterialApp.router(
      onGenerateTitle: (context) => context.l10n.appTitle,
      debugShowCheckedModeBanner: false,
      theme: buildLightTheme(),
      locale: language.locale,
      supportedLocales: AppLocalizations.supportedLocales,
      localizationsDelegates: const [
        AppLocalizations.delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      localeListResolutionCallback: (preferred, supported) {
        final languageCode = preferred?.firstOrNull?.languageCode;
        for (final locale in supported) {
          if (locale.languageCode == languageCode) return locale;
        }
        return const Locale('ko');
      },
      routerConfig: appRouter,
    );
  }
}
