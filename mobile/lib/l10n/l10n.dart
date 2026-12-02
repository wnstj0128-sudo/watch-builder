import 'package:flutter/widgets.dart';
import 'package:watch_builder/l10n/generated/app_localizations.dart';

export 'package:watch_builder/l10n/generated/app_localizations.dart';

extension AppLocalizationsContext on BuildContext {
  AppLocalizations get l10n => AppLocalizations.of(this);
}

extension CatalogLocalizations on AppLocalizations {
  String partCategory(String value) => switch (value) {
    'STRAP' => strap,
    'BRACELET' => bracelet,
    'BEZEL' => bezel,
    'CRYSTAL' => crystal,
    'SPRING_BAR' => springBar,
    'OTHER' => otherParts,
    _ => value.replaceAll('_', ' '),
  };

  String partSubcategory(String value) => switch (value) {
    'CONSUMABLE' => consumables,
    'SPRING_BAR' => springBar,
    'WATCH_FILM' => watchFilm,
    'OTHER' => otherParts,
    _ => value.replaceAll('_', ' '),
  };

  String partFilterValue(String value) => switch (value.toUpperCase()) {
    'LEATHER' => leather,
    'RUBBER' => rubber,
    'FKM RUBBER' => fkmRubber,
    'SILICONE' => silicone,
    'NYLON' => nylon,
    'FABRIC' => fabric,
    'METAL' => metal,
    'STAINLESS STEEL' => stainlessSteel,
    'TITANIUM' => titanium,
    'BLACK' => black,
    'BROWN' => brown,
    'BLUE' => blue,
    'NAVY BLUE' => navyBlue,
    'GREEN' => green,
    'GRAY' || 'GREY' => gray,
    'WHITE' => white,
    'RED' => red,
    'SILVER' => silver,
    'GOLD' => gold,
    'ORANGE' => orange,
    'BEIGE' => beige,
    'STRAIGHT' => straight,
    'CURVED' => curved,
    'FITTED' => fitted,
    'SOLID' => solid,
    'SAPPHIRE' => sapphire,
    'MINERAL' => mineral,
    'ACRYLIC' => acrylic,
    'FLAT' => flat,
    'SINGLE DOME' || 'SINGLE_DOME' => singleDome,
    'DOUBLE DOME' || 'DOUBLE_DOME' => doubleDome,
    'AR' => arCoating,
    'NO AR' || 'NO_AR' => noAr,
    'JUBILEE' => jubilee,
    'OYSTER' => oyster,
    'ENGINEER' => engineer,
    'MILANESE' => milanese,
    'BEADS OF RICE' => beadsOfRice,
    'INTEGRATED' => integrated,
    'DIVE' => dive,
    'GMT' => gmt,
    'PILOT' => pilot,
    'DRESS' => dress,
    'TACHYMETER' => tachymeter,
    'CONSUMABLE' ||
    'SPRING_BAR' ||
    'WATCH_FILM' ||
    'OTHER' => partSubcategory(value.toUpperCase()),
    _ => value,
  };

  String compatibilityStatus(String value) => switch (value) {
    'VERIFIED' ||
    'OFFICIAL_VERIFIED' ||
    'TRUSTED_VERIFIED' ||
    'REVIEWED' => verified,
    'SPEC_MATCH' => specMatch,
    'LIKELY' => likelyCompatible,
    'UNVERIFIED' => unverified,
    'INCOMPATIBLE' => notCompatible,
    'SAMPLE' => sample,
    'PLACEHOLDER' => placeholder,
    _ => value.replaceAll('_', ' '),
  };

  String method(String value) => switch (value) {
    'MANUFACTURER' => manufacturer,
    'MANUAL_REVIEW' => manualReview,
    'RULE_ENGINE' => ruleEngine,
    'COMMUNITY' => community,
    _ => unknown,
  };

  String compatibilityRuleLabel(String value) {
    final normalized = value.toLowerCase().replaceAll(RegExp(r'[^a-z]'), '');
    if (normalized.contains('lugwidth')) return ruleLugWidth;
    if (normalized.contains('manufacturerfitment')) {
      return ruleManufacturerFitment;
    }
    if (normalized.contains('mount')) return ruleMountType;
    if (normalized.contains('springbar')) return ruleSpringBar;
    if (normalized.contains('clearance')) return ruleCaseClearance;
    return value;
  }

  String compatibilityRuleExplanation(String status) =>
      switch (status.toLowerCase()) {
        'passed' => rulePassed,
        'pass' => rulePassed,
        'failed' => ruleFailed,
        'fail' => ruleFailed,
        _ => ruleUnknown,
      };

  String compatibilityEvidenceSummary(String type) => switch (type) {
    'MANUFACTURER_COMPATIBILITY' => manufacturerCompatibilityEvidence,
    'OFFICIAL_SPEC' || 'DIMENSION_MATCH' => dimensionMatchEvidence,
    _ => compatibilitySources,
  };
}
