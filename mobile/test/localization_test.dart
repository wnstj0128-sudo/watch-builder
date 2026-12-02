import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:watch_builder/l10n/l10n.dart';

void main() {
  for (final locale in const [Locale('ko'), Locale('en')]) {
    testWidgets('catalog domain values localize for ${locale.languageCode}', (
      tester,
    ) async {
      late AppLocalizations l10n;
      await tester.pumpWidget(
        MaterialApp(
          locale: locale,
          supportedLocales: AppLocalizations.supportedLocales,
          localizationsDelegates: const [
            AppLocalizations.delegate,
            GlobalMaterialLocalizations.delegate,
            GlobalWidgetsLocalizations.delegate,
            GlobalCupertinoLocalizations.delegate,
          ],
          home: Builder(
            builder: (context) {
              l10n = context.l10n;
              return const SizedBox();
            },
          ),
        ),
      );

      expect(
        l10n.partCategory('STRAP'),
        locale.languageCode == 'ko' ? '스트랩' : 'Strap',
      );
      expect(
        l10n.compatibilityStatus('SPEC_MATCH'),
        locale.languageCode == 'ko' ? '제원 일치' : 'Spec Match',
      );
      expect(l10n.partCategory('STRAP'), isNot('STRAP'));
      expect(
        l10n.partFilterValue('FKM rubber'),
        locale.languageCode == 'ko' ? 'FKM 러버' : 'FKM rubber',
      );
    });
  }
}
