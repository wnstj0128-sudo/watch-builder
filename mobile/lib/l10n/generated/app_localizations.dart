import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter/widgets.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:intl/intl.dart' as intl;

import 'app_localizations_en.dart';
import 'app_localizations_ko.dart';

// ignore_for_file: type=lint

/// Callers can lookup localized strings with an instance of AppLocalizations
/// returned by `AppLocalizations.of(context)`.
///
/// Applications need to include `AppLocalizations.delegate()` in their app's
/// `localizationDelegates` list, and the locales they support in the app's
/// `supportedLocales` list. For example:
///
/// ```dart
/// import 'generated/app_localizations.dart';
///
/// return MaterialApp(
///   localizationsDelegates: AppLocalizations.localizationsDelegates,
///   supportedLocales: AppLocalizations.supportedLocales,
///   home: MyApplicationHome(),
/// );
/// ```
///
/// ## Update pubspec.yaml
///
/// Please make sure to update your pubspec.yaml to include the following
/// packages:
///
/// ```yaml
/// dependencies:
///   # Internationalization support.
///   flutter_localizations:
///     sdk: flutter
///   intl: any # Use the pinned version from flutter_localizations
///
///   # Rest of dependencies
/// ```
///
/// ## iOS Applications
///
/// iOS applications define key application metadata, including supported
/// locales, in an Info.plist file that is built into the application bundle.
/// To configure the locales supported by your app, you’ll need to edit this
/// file.
///
/// First, open your project’s ios/Runner.xcworkspace Xcode workspace file.
/// Then, in the Project Navigator, open the Info.plist file under the Runner
/// project’s Runner folder.
///
/// Next, select the Information Property List item, select Add Item from the
/// Editor menu, then select Localizations from the pop-up menu.
///
/// Select and expand the newly-created Localizations item then, for each
/// locale your application supports, add a new item and select the locale
/// you wish to add from the pop-up menu in the Value field. This list should
/// be consistent with the languages listed in the AppLocalizations.supportedLocales
/// property.
abstract class AppLocalizations {
  AppLocalizations(String locale)
    : localeName = intl.Intl.canonicalizedLocale(locale.toString());

  final String localeName;

  static AppLocalizations of(BuildContext context) {
    return Localizations.of<AppLocalizations>(context, AppLocalizations)!;
  }

  static const LocalizationsDelegate<AppLocalizations> delegate =
      _AppLocalizationsDelegate();

  /// A list of this localizations delegate along with the default localizations
  /// delegates.
  ///
  /// Returns a list of localizations delegates containing this delegate along with
  /// GlobalMaterialLocalizations.delegate, GlobalCupertinoLocalizations.delegate,
  /// and GlobalWidgetsLocalizations.delegate.
  ///
  /// Additional delegates can be added by appending to this list in
  /// MaterialApp. This list does not have to be used at all if a custom list
  /// of delegates is preferred or required.
  static const List<LocalizationsDelegate<dynamic>> localizationsDelegates =
      <LocalizationsDelegate<dynamic>>[
        delegate,
        GlobalMaterialLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
      ];

  /// A list of this localizations delegate's supported locales.
  static const List<Locale> supportedLocales = <Locale>[
    Locale('en'),
    Locale('ko'),
  ];

  /// No description provided for @appTitle.
  ///
  /// In en, this message translates to:
  /// **'Watch Builder'**
  String get appTitle;

  /// No description provided for @home.
  ///
  /// In en, this message translates to:
  /// **'Home'**
  String get home;

  /// No description provided for @search.
  ///
  /// In en, this message translates to:
  /// **'Search'**
  String get search;

  /// No description provided for @myWatches.
  ///
  /// In en, this message translates to:
  /// **'My Watches'**
  String get myWatches;

  /// No description provided for @settings.
  ///
  /// In en, this message translates to:
  /// **'Settings'**
  String get settings;

  /// No description provided for @language.
  ///
  /// In en, this message translates to:
  /// **'Language'**
  String get language;

  /// No description provided for @systemDefault.
  ///
  /// In en, this message translates to:
  /// **'System default'**
  String get systemDefault;

  /// No description provided for @korean.
  ///
  /// In en, this message translates to:
  /// **'한국어'**
  String get korean;

  /// No description provided for @english.
  ///
  /// In en, this message translates to:
  /// **'English'**
  String get english;

  /// No description provided for @popularWatches.
  ///
  /// In en, this message translates to:
  /// **'Popular Watches'**
  String get popularWatches;

  /// No description provided for @exploreParts.
  ///
  /// In en, this message translates to:
  /// **'Find Compatible Parts'**
  String get exploreParts;

  /// No description provided for @compatibleParts.
  ///
  /// In en, this message translates to:
  /// **'Compatible Parts'**
  String get compatibleParts;

  /// No description provided for @specifications.
  ///
  /// In en, this message translates to:
  /// **'Specifications'**
  String get specifications;

  /// No description provided for @keySpecifications.
  ///
  /// In en, this message translates to:
  /// **'Key specifications'**
  String get keySpecifications;

  /// No description provided for @detailedSpecifications.
  ///
  /// In en, this message translates to:
  /// **'Detailed specifications'**
  String get detailedSpecifications;

  /// No description provided for @whereToBuy.
  ///
  /// In en, this message translates to:
  /// **'Where to Buy'**
  String get whereToBuy;

  /// No description provided for @addWatch.
  ///
  /// In en, this message translates to:
  /// **'Add to My Watches'**
  String get addWatch;

  /// No description provided for @removeWatch.
  ///
  /// In en, this message translates to:
  /// **'Remove from My Watches'**
  String get removeWatch;

  /// No description provided for @findCompatibleParts.
  ///
  /// In en, this message translates to:
  /// **'Find Compatible Parts'**
  String get findCompatibleParts;

  /// No description provided for @compatibility.
  ///
  /// In en, this message translates to:
  /// **'Compatibility'**
  String get compatibility;

  /// No description provided for @verified.
  ///
  /// In en, this message translates to:
  /// **'Verified'**
  String get verified;

  /// No description provided for @specMatch.
  ///
  /// In en, this message translates to:
  /// **'Spec Match'**
  String get specMatch;

  /// No description provided for @likelyCompatible.
  ///
  /// In en, this message translates to:
  /// **'Likely Compatible'**
  String get likelyCompatible;

  /// No description provided for @unverified.
  ///
  /// In en, this message translates to:
  /// **'Unverified'**
  String get unverified;

  /// No description provided for @notCompatible.
  ///
  /// In en, this message translates to:
  /// **'Not Compatible'**
  String get notCompatible;

  /// No description provided for @sample.
  ///
  /// In en, this message translates to:
  /// **'Sample'**
  String get sample;

  /// No description provided for @placeholder.
  ///
  /// In en, this message translates to:
  /// **'Placeholder'**
  String get placeholder;

  /// No description provided for @retry.
  ///
  /// In en, this message translates to:
  /// **'Retry'**
  String get retry;

  /// No description provided for @unknown.
  ///
  /// In en, this message translates to:
  /// **'Unknown'**
  String get unknown;

  /// No description provided for @noWatchesFound.
  ///
  /// In en, this message translates to:
  /// **'No watches found'**
  String get noWatchesFound;

  /// No description provided for @noWatchesFoundMessage.
  ///
  /// In en, this message translates to:
  /// **'Try a different model or reference number.'**
  String get noWatchesFoundMessage;

  /// No description provided for @noCompatibleParts.
  ///
  /// In en, this message translates to:
  /// **'No Compatible Parts'**
  String get noCompatibleParts;

  /// No description provided for @noCompatiblePartsMessage.
  ///
  /// In en, this message translates to:
  /// **'No compatible parts are currently available in this category.'**
  String get noCompatiblePartsMessage;

  /// No description provided for @addYourFirstWatch.
  ///
  /// In en, this message translates to:
  /// **'Add Your First Watch'**
  String get addYourFirstWatch;

  /// No description provided for @changeWatch.
  ///
  /// In en, this message translates to:
  /// **'Change'**
  String get changeWatch;

  /// No description provided for @currentWatch.
  ///
  /// In en, this message translates to:
  /// **'Current Watch'**
  String get currentWatch;

  /// No description provided for @searchWatches.
  ///
  /// In en, this message translates to:
  /// **'Search Watches'**
  String get searchWatches;

  /// No description provided for @watchSearchHint.
  ///
  /// In en, this message translates to:
  /// **'Search brand, model, or reference'**
  String get watchSearchHint;

  /// No description provided for @searchByReference.
  ///
  /// In en, this message translates to:
  /// **'Search by model or reference'**
  String get searchByReference;

  /// No description provided for @searchSuggestion.
  ///
  /// In en, this message translates to:
  /// **'Try SKX007, PRX, or Submariner.'**
  String get searchSuggestion;

  /// No description provided for @modelAutocompleteHint.
  ///
  /// In en, this message translates to:
  /// **'Enter at least two letters to find watch models.'**
  String get modelAutocompleteHint;

  /// No description provided for @recentSearches.
  ///
  /// In en, this message translates to:
  /// **'Recent watches'**
  String get recentSearches;

  /// No description provided for @watchSearchFailed.
  ///
  /// In en, this message translates to:
  /// **'We couldn\'t search for watches.'**
  String get watchSearchFailed;

  /// No description provided for @searchTimeoutMessage.
  ///
  /// In en, this message translates to:
  /// **'The search request timed out. Please try again.'**
  String get searchTimeoutMessage;

  /// No description provided for @homeEyebrow.
  ///
  /// In en, this message translates to:
  /// **'WATCH-CENTERED COMPATIBILITY'**
  String get homeEyebrow;

  /// No description provided for @homeTitleEmpty.
  ///
  /// In en, this message translates to:
  /// **'Choose a watch to get started'**
  String get homeTitleEmpty;

  /// No description provided for @homeTitleSaved.
  ///
  /// In en, this message translates to:
  /// **'Parts that fit your watch'**
  String get homeTitleSaved;

  /// No description provided for @homeMessageEmpty.
  ///
  /// In en, this message translates to:
  /// **'Select a watch first, then compare only parts that are compatible with it.'**
  String get homeMessageEmpty;

  /// No description provided for @homeMessageSaved.
  ///
  /// In en, this message translates to:
  /// **'Review specifications, compatibility evidence, and marketplace offers in one flow.'**
  String get homeMessageSaved;

  /// No description provided for @yourWatches.
  ///
  /// In en, this message translates to:
  /// **'Your Watches'**
  String get yourWatches;

  /// No description provided for @viewAll.
  ///
  /// In en, this message translates to:
  /// **'View all'**
  String get viewAll;

  /// No description provided for @noWatchesAdded.
  ///
  /// In en, this message translates to:
  /// **'No watches added yet.'**
  String get noWatchesAdded;

  /// No description provided for @addAWatch.
  ///
  /// In en, this message translates to:
  /// **'Add a watch'**
  String get addAWatch;

  /// No description provided for @selectWatchFirst.
  ///
  /// In en, this message translates to:
  /// **'Select a watch before searching for compatible parts.'**
  String get selectWatchFirst;

  /// No description provided for @selectWatch.
  ///
  /// In en, this message translates to:
  /// **'Select a watch'**
  String get selectWatch;

  /// No description provided for @watchDetail.
  ///
  /// In en, this message translates to:
  /// **'Watch Detail'**
  String get watchDetail;

  /// No description provided for @reference.
  ///
  /// In en, this message translates to:
  /// **'Reference {reference}'**
  String reference(String reference);

  /// No description provided for @referenceShort.
  ///
  /// In en, this message translates to:
  /// **'Ref. {reference}'**
  String referenceShort(String reference);

  /// No description provided for @caseDiameter.
  ///
  /// In en, this message translates to:
  /// **'Case diameter'**
  String get caseDiameter;

  /// No description provided for @caseLength.
  ///
  /// In en, this message translates to:
  /// **'Case length'**
  String get caseLength;

  /// No description provided for @thickness.
  ///
  /// In en, this message translates to:
  /// **'Thickness'**
  String get thickness;

  /// No description provided for @lugWidth.
  ///
  /// In en, this message translates to:
  /// **'Lug width'**
  String get lugWidth;

  /// No description provided for @lugToLug.
  ///
  /// In en, this message translates to:
  /// **'Lug to lug'**
  String get lugToLug;

  /// No description provided for @movement.
  ///
  /// In en, this message translates to:
  /// **'Movement'**
  String get movement;

  /// No description provided for @powerReserve.
  ///
  /// In en, this message translates to:
  /// **'Power reserve'**
  String get powerReserve;

  /// No description provided for @waterResistance.
  ///
  /// In en, this message translates to:
  /// **'Water resistance'**
  String get waterResistance;

  /// No description provided for @crystalType.
  ///
  /// In en, this message translates to:
  /// **'Crystal'**
  String get crystalType;

  /// No description provided for @caseMaterial.
  ///
  /// In en, this message translates to:
  /// **'Case material'**
  String get caseMaterial;

  /// No description provided for @bezelMaterial.
  ///
  /// In en, this message translates to:
  /// **'Bezel material'**
  String get bezelMaterial;

  /// No description provided for @weight.
  ///
  /// In en, this message translates to:
  /// **'Weight'**
  String get weight;

  /// No description provided for @functions.
  ///
  /// In en, this message translates to:
  /// **'Functions'**
  String get functions;

  /// No description provided for @dialColor.
  ///
  /// In en, this message translates to:
  /// **'Dial color'**
  String get dialColor;

  /// No description provided for @bezelType.
  ///
  /// In en, this message translates to:
  /// **'Bezel type'**
  String get bezelType;

  /// No description provided for @crownType.
  ///
  /// In en, this message translates to:
  /// **'Crown type'**
  String get crownType;

  /// No description provided for @sampleDataNotice.
  ///
  /// In en, this message translates to:
  /// **'Sample and unverified specifications must be confirmed with the seller before purchase.'**
  String get sampleDataNotice;

  /// No description provided for @strap.
  ///
  /// In en, this message translates to:
  /// **'Strap'**
  String get strap;

  /// No description provided for @bracelet.
  ///
  /// In en, this message translates to:
  /// **'Bracelet'**
  String get bracelet;

  /// No description provided for @bezel.
  ///
  /// In en, this message translates to:
  /// **'Bezel'**
  String get bezel;

  /// No description provided for @crystal.
  ///
  /// In en, this message translates to:
  /// **'Crystal'**
  String get crystal;

  /// No description provided for @springBar.
  ///
  /// In en, this message translates to:
  /// **'Spring Bar'**
  String get springBar;

  /// No description provided for @otherParts.
  ///
  /// In en, this message translates to:
  /// **'Other'**
  String get otherParts;

  /// No description provided for @consumables.
  ///
  /// In en, this message translates to:
  /// **'Consumables'**
  String get consumables;

  /// No description provided for @watchFilm.
  ///
  /// In en, this message translates to:
  /// **'Watch Film'**
  String get watchFilm;

  /// No description provided for @filters.
  ///
  /// In en, this message translates to:
  /// **'Filters'**
  String get filters;

  /// No description provided for @clearFilters.
  ///
  /// In en, this message translates to:
  /// **'Clear filters'**
  String get clearFilters;

  /// No description provided for @color.
  ///
  /// In en, this message translates to:
  /// **'Color'**
  String get color;

  /// No description provided for @style.
  ///
  /// In en, this message translates to:
  /// **'Style'**
  String get style;

  /// No description provided for @braceletType.
  ///
  /// In en, this message translates to:
  /// **'Bracelet type'**
  String get braceletType;

  /// No description provided for @partType.
  ///
  /// In en, this message translates to:
  /// **'Part type'**
  String get partType;

  /// No description provided for @leather.
  ///
  /// In en, this message translates to:
  /// **'Leather'**
  String get leather;

  /// No description provided for @rubber.
  ///
  /// In en, this message translates to:
  /// **'Rubber'**
  String get rubber;

  /// No description provided for @fkmRubber.
  ///
  /// In en, this message translates to:
  /// **'FKM rubber'**
  String get fkmRubber;

  /// No description provided for @nylon.
  ///
  /// In en, this message translates to:
  /// **'Nylon'**
  String get nylon;

  /// No description provided for @fabric.
  ///
  /// In en, this message translates to:
  /// **'Fabric'**
  String get fabric;

  /// No description provided for @metal.
  ///
  /// In en, this message translates to:
  /// **'Metal'**
  String get metal;

  /// No description provided for @black.
  ///
  /// In en, this message translates to:
  /// **'Black'**
  String get black;

  /// No description provided for @brown.
  ///
  /// In en, this message translates to:
  /// **'Brown'**
  String get brown;

  /// No description provided for @blue.
  ///
  /// In en, this message translates to:
  /// **'Blue'**
  String get blue;

  /// No description provided for @green.
  ///
  /// In en, this message translates to:
  /// **'Green'**
  String get green;

  /// No description provided for @gray.
  ///
  /// In en, this message translates to:
  /// **'Gray'**
  String get gray;

  /// No description provided for @white.
  ///
  /// In en, this message translates to:
  /// **'White'**
  String get white;

  /// No description provided for @red.
  ///
  /// In en, this message translates to:
  /// **'Red'**
  String get red;

  /// No description provided for @silver.
  ///
  /// In en, this message translates to:
  /// **'Silver'**
  String get silver;

  /// No description provided for @gold.
  ///
  /// In en, this message translates to:
  /// **'Gold'**
  String get gold;

  /// No description provided for @jubilee.
  ///
  /// In en, this message translates to:
  /// **'Jubilee'**
  String get jubilee;

  /// No description provided for @oyster.
  ///
  /// In en, this message translates to:
  /// **'Oyster'**
  String get oyster;

  /// No description provided for @engineer.
  ///
  /// In en, this message translates to:
  /// **'Engineer'**
  String get engineer;

  /// No description provided for @milanese.
  ///
  /// In en, this message translates to:
  /// **'Milanese'**
  String get milanese;

  /// No description provided for @beadsOfRice.
  ///
  /// In en, this message translates to:
  /// **'Beads of Rice'**
  String get beadsOfRice;

  /// No description provided for @integrated.
  ///
  /// In en, this message translates to:
  /// **'Integrated'**
  String get integrated;

  /// No description provided for @dive.
  ///
  /// In en, this message translates to:
  /// **'Dive'**
  String get dive;

  /// No description provided for @gmt.
  ///
  /// In en, this message translates to:
  /// **'GMT'**
  String get gmt;

  /// No description provided for @pilot.
  ///
  /// In en, this message translates to:
  /// **'Pilot'**
  String get pilot;

  /// No description provided for @dress.
  ///
  /// In en, this message translates to:
  /// **'Dress'**
  String get dress;

  /// No description provided for @tachymeter.
  ///
  /// In en, this message translates to:
  /// **'Tachymeter'**
  String get tachymeter;

  /// No description provided for @compatibleCount.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =0{No compatible parts} =1{1 compatible part} other{{count} compatible parts}}'**
  String compatibleCount(int count);

  /// No description provided for @compatibleWith.
  ///
  /// In en, this message translates to:
  /// **'Compatible with {watch}'**
  String compatibleWith(String watch);

  /// No description provided for @partCount.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =0{No compatible parts} =1{1 compatible part} other{{count} compatible parts}}'**
  String partCount(int count);

  /// No description provided for @sort.
  ///
  /// In en, this message translates to:
  /// **'Sort'**
  String get sort;

  /// No description provided for @sortCompatibility.
  ///
  /// In en, this message translates to:
  /// **'Compatibility'**
  String get sortCompatibility;

  /// No description provided for @sortPriceLow.
  ///
  /// In en, this message translates to:
  /// **'Lowest price'**
  String get sortPriceLow;

  /// No description provided for @sortPriceHigh.
  ///
  /// In en, this message translates to:
  /// **'Highest price'**
  String get sortPriceHigh;

  /// No description provided for @sortPopular.
  ///
  /// In en, this message translates to:
  /// **'Most offers'**
  String get sortPopular;

  /// No description provided for @brand.
  ///
  /// In en, this message translates to:
  /// **'Brand'**
  String get brand;

  /// No description provided for @price.
  ///
  /// In en, this message translates to:
  /// **'Price'**
  String get price;

  /// No description provided for @material.
  ///
  /// In en, this message translates to:
  /// **'Material'**
  String get material;

  /// No description provided for @noPricedOffers.
  ///
  /// In en, this message translates to:
  /// **'No priced offers'**
  String get noPricedOffers;

  /// No description provided for @fromPrice.
  ///
  /// In en, this message translates to:
  /// **'From {price} · {count, plural, =1{1 seller} other{{count} sellers}}'**
  String fromPrice(String price, int count);

  /// No description provided for @partDetail.
  ///
  /// In en, this message translates to:
  /// **'Part Detail'**
  String get partDetail;

  /// No description provided for @unbranded.
  ///
  /// In en, this message translates to:
  /// **'Unbranded'**
  String get unbranded;

  /// No description provided for @verificationMethod.
  ///
  /// In en, this message translates to:
  /// **'Method: {method}'**
  String verificationMethod(String method);

  /// No description provided for @manufacturer.
  ///
  /// In en, this message translates to:
  /// **'Manufacturer'**
  String get manufacturer;

  /// No description provided for @manualReview.
  ///
  /// In en, this message translates to:
  /// **'Manual review'**
  String get manualReview;

  /// No description provided for @ruleEngine.
  ///
  /// In en, this message translates to:
  /// **'Rule engine'**
  String get ruleEngine;

  /// No description provided for @community.
  ///
  /// In en, this message translates to:
  /// **'Community'**
  String get community;

  /// No description provided for @width.
  ///
  /// In en, this message translates to:
  /// **'Width'**
  String get width;

  /// No description provided for @mounting.
  ///
  /// In en, this message translates to:
  /// **'Mount type'**
  String get mounting;

  /// No description provided for @endType.
  ///
  /// In en, this message translates to:
  /// **'End type'**
  String get endType;

  /// No description provided for @noOffersYet.
  ///
  /// In en, this message translates to:
  /// **'No offers yet'**
  String get noOffersYet;

  /// No description provided for @noOffersMessage.
  ///
  /// In en, this message translates to:
  /// **'Verified marketplace offers will appear here when available.'**
  String get noOffersMessage;

  /// No description provided for @priceUnavailable.
  ///
  /// In en, this message translates to:
  /// **'Price unavailable'**
  String get priceUnavailable;

  /// No description provided for @buy.
  ///
  /// In en, this message translates to:
  /// **'Buy'**
  String get buy;

  /// No description provided for @samplePriceNotice.
  ///
  /// In en, this message translates to:
  /// **'Development sample price · not a live marketplace offer'**
  String get samplePriceNotice;

  /// No description provided for @openMarketplaceError.
  ///
  /// In en, this message translates to:
  /// **'Could not open the marketplace page.'**
  String get openMarketplaceError;

  /// No description provided for @currentWatchCompatibility.
  ///
  /// In en, this message translates to:
  /// **'Compatibility with {watch}'**
  String currentWatchCompatibility(String watch);

  /// No description provided for @rulePassed.
  ///
  /// In en, this message translates to:
  /// **'Specification matches.'**
  String get rulePassed;

  /// No description provided for @ruleFailed.
  ///
  /// In en, this message translates to:
  /// **'Specification does not match.'**
  String get ruleFailed;

  /// No description provided for @ruleUnknown.
  ///
  /// In en, this message translates to:
  /// **'More specification data is required.'**
  String get ruleUnknown;

  /// No description provided for @ruleLugWidth.
  ///
  /// In en, this message translates to:
  /// **'Lug width'**
  String get ruleLugWidth;

  /// No description provided for @ruleMountType.
  ///
  /// In en, this message translates to:
  /// **'Mount type'**
  String get ruleMountType;

  /// No description provided for @ruleSpringBar.
  ///
  /// In en, this message translates to:
  /// **'Spring bar'**
  String get ruleSpringBar;

  /// No description provided for @ruleCaseClearance.
  ///
  /// In en, this message translates to:
  /// **'Case clearance'**
  String get ruleCaseClearance;

  /// No description provided for @dataTrust.
  ///
  /// In en, this message translates to:
  /// **'Data trust'**
  String get dataTrust;

  /// No description provided for @dataTrustMessage.
  ///
  /// In en, this message translates to:
  /// **'Verification and sponsored marketplace status are evaluated independently.'**
  String get dataTrustMessage;

  /// No description provided for @localCollection.
  ///
  /// In en, this message translates to:
  /// **'Local collection'**
  String get localCollection;

  /// No description provided for @localCollectionMessage.
  ///
  /// In en, this message translates to:
  /// **'My Watches and language settings are stored only on this device.'**
  String get localCollectionMessage;

  /// No description provided for @settingsNotice.
  ///
  /// In en, this message translates to:
  /// **'Sample catalog data is provided for development and is not purchase advice.'**
  String get settingsNotice;

  /// No description provided for @loadError.
  ///
  /// In en, this message translates to:
  /// **'We couldn\'t load the data.'**
  String get loadError;

  /// No description provided for @connectionError.
  ///
  /// In en, this message translates to:
  /// **'Could not connect to the server. Check that the backend is running.'**
  String get connectionError;

  /// No description provided for @timeoutError.
  ///
  /// In en, this message translates to:
  /// **'The server took too long to respond.'**
  String get timeoutError;

  /// No description provided for @requestError.
  ///
  /// In en, this message translates to:
  /// **'The request could not be completed.'**
  String get requestError;

  /// No description provided for @watchLoadError.
  ///
  /// In en, this message translates to:
  /// **'Could not load this watch.'**
  String get watchLoadError;

  /// No description provided for @addedToMyWatches.
  ///
  /// In en, this message translates to:
  /// **'Added to My Watches.'**
  String get addedToMyWatches;

  /// No description provided for @removedFromMyWatches.
  ///
  /// In en, this message translates to:
  /// **'Removed from My Watches.'**
  String get removedFromMyWatches;

  /// No description provided for @savedWatchCount.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 watch saved on this device} other{{count} watches saved on this device}}'**
  String savedWatchCount(int count);

  /// No description provided for @watchSpecsSummary.
  ///
  /// In en, this message translates to:
  /// **'{diameter} case · {lug} lug · {movement}'**
  String watchSpecsSummary(String diameter, String lug, String movement);

  /// No description provided for @languageChanged.
  ///
  /// In en, this message translates to:
  /// **'Language updated'**
  String get languageChanged;

  /// No description provided for @imageSource.
  ///
  /// In en, this message translates to:
  /// **'Image source'**
  String get imageSource;

  /// No description provided for @compatibilitySources.
  ///
  /// In en, this message translates to:
  /// **'Compatibility sources'**
  String get compatibilitySources;

  /// No description provided for @ruleManufacturerFitment.
  ///
  /// In en, this message translates to:
  /// **'Manufacturer fitment'**
  String get ruleManufacturerFitment;

  /// No description provided for @manufacturerCompatibilityEvidence.
  ///
  /// In en, this message translates to:
  /// **'The manufacturer explicitly lists this watch as compatible.'**
  String get manufacturerCompatibilityEvidence;

  /// No description provided for @dimensionMatchEvidence.
  ///
  /// In en, this message translates to:
  /// **'The relevant dimensions match.'**
  String get dimensionMatchEvidence;

  /// No description provided for @viewSource.
  ///
  /// In en, this message translates to:
  /// **'View source'**
  String get viewSource;

  /// No description provided for @stockInStock.
  ///
  /// In en, this message translates to:
  /// **'In stock'**
  String get stockInStock;

  /// No description provided for @stockOutOfStock.
  ///
  /// In en, this message translates to:
  /// **'Out of stock'**
  String get stockOutOfStock;

  /// No description provided for @stockUnknown.
  ///
  /// In en, this message translates to:
  /// **'Check availability'**
  String get stockUnknown;

  /// No description provided for @updatedAt.
  ///
  /// In en, this message translates to:
  /// **'Updated {time}'**
  String updatedAt(String time);

  /// No description provided for @priceMayBeOutdated.
  ///
  /// In en, this message translates to:
  /// **'Price information may be outdated.'**
  String get priceMayBeOutdated;

  /// No description provided for @reset.
  ///
  /// In en, this message translates to:
  /// **'Reset'**
  String get reset;

  /// No description provided for @marketplace.
  ///
  /// In en, this message translates to:
  /// **'Seller'**
  String get marketplace;

  /// No description provided for @endLink.
  ///
  /// In en, this message translates to:
  /// **'End link'**
  String get endLink;

  /// No description provided for @outerDiameter.
  ///
  /// In en, this message translates to:
  /// **'Outer diameter'**
  String get outerDiameter;

  /// No description provided for @innerDiameter.
  ///
  /// In en, this message translates to:
  /// **'Inner diameter'**
  String get innerDiameter;

  /// No description provided for @shape.
  ///
  /// In en, this message translates to:
  /// **'Shape'**
  String get shape;

  /// No description provided for @coating.
  ///
  /// In en, this message translates to:
  /// **'Coating'**
  String get coating;

  /// No description provided for @diameter.
  ///
  /// In en, this message translates to:
  /// **'Diameter'**
  String get diameter;

  /// No description provided for @length.
  ///
  /// In en, this message translates to:
  /// **'Length'**
  String get length;

  /// No description provided for @shoulderType.
  ///
  /// In en, this message translates to:
  /// **'Shoulder type'**
  String get shoulderType;

  /// No description provided for @watchModel.
  ///
  /// In en, this message translates to:
  /// **'Watch model'**
  String get watchModel;

  /// No description provided for @coverageType.
  ///
  /// In en, this message translates to:
  /// **'Coverage type'**
  String get coverageType;

  /// No description provided for @pricedProductsOnly.
  ///
  /// In en, this message translates to:
  /// **'Products with price information'**
  String get pricedProductsOnly;

  /// No description provided for @showResults.
  ///
  /// In en, this message translates to:
  /// **'Show results'**
  String get showResults;

  /// No description provided for @sortRecommended.
  ///
  /// In en, this message translates to:
  /// **'Recommended'**
  String get sortRecommended;

  /// No description provided for @sortNewest.
  ///
  /// In en, this message translates to:
  /// **'Newest'**
  String get sortNewest;

  /// No description provided for @silicone.
  ///
  /// In en, this message translates to:
  /// **'Silicone'**
  String get silicone;

  /// No description provided for @stainlessSteel.
  ///
  /// In en, this message translates to:
  /// **'Stainless steel'**
  String get stainlessSteel;

  /// No description provided for @titanium.
  ///
  /// In en, this message translates to:
  /// **'Titanium'**
  String get titanium;

  /// No description provided for @beige.
  ///
  /// In en, this message translates to:
  /// **'Beige'**
  String get beige;

  /// No description provided for @straight.
  ///
  /// In en, this message translates to:
  /// **'Straight'**
  String get straight;

  /// No description provided for @curved.
  ///
  /// In en, this message translates to:
  /// **'Curved'**
  String get curved;

  /// No description provided for @fitted.
  ///
  /// In en, this message translates to:
  /// **'Fitted'**
  String get fitted;

  /// No description provided for @solid.
  ///
  /// In en, this message translates to:
  /// **'Solid'**
  String get solid;

  /// No description provided for @sapphire.
  ///
  /// In en, this message translates to:
  /// **'Sapphire'**
  String get sapphire;

  /// No description provided for @mineral.
  ///
  /// In en, this message translates to:
  /// **'Mineral'**
  String get mineral;

  /// No description provided for @acrylic.
  ///
  /// In en, this message translates to:
  /// **'Acrylic'**
  String get acrylic;

  /// No description provided for @flat.
  ///
  /// In en, this message translates to:
  /// **'Flat'**
  String get flat;

  /// No description provided for @singleDome.
  ///
  /// In en, this message translates to:
  /// **'Single dome'**
  String get singleDome;

  /// No description provided for @doubleDome.
  ///
  /// In en, this message translates to:
  /// **'Double dome'**
  String get doubleDome;

  /// No description provided for @arCoating.
  ///
  /// In en, this message translates to:
  /// **'AR coating'**
  String get arCoating;

  /// No description provided for @noAr.
  ///
  /// In en, this message translates to:
  /// **'No AR'**
  String get noAr;

  /// No description provided for @sellerCount.
  ///
  /// In en, this message translates to:
  /// **'{count, plural, =1{1 seller} other{{count} sellers}}'**
  String sellerCount(int count);

  /// No description provided for @priceUnavailableWithSellers.
  ///
  /// In en, this message translates to:
  /// **'Price unavailable · {count, plural, =1{1 seller} other{{count} sellers}}'**
  String priceUnavailableWithSellers(int count);

  /// No description provided for @availabilityCheckedHours.
  ///
  /// In en, this message translates to:
  /// **'Checked {hours, plural, =1{1 hour} other{{hours} hours}} ago'**
  String availabilityCheckedHours(int hours);

  /// No description provided for @availabilityCheckedDate.
  ///
  /// In en, this message translates to:
  /// **'Checked {date}'**
  String availabilityCheckedDate(String date);

  /// No description provided for @sellerAvailabilityCheck.
  ///
  /// In en, this message translates to:
  /// **'Check availability with the seller'**
  String get sellerAvailabilityCheck;

  /// No description provided for @navyBlue.
  ///
  /// In en, this message translates to:
  /// **'Navy blue'**
  String get navyBlue;

  /// No description provided for @orange.
  ///
  /// In en, this message translates to:
  /// **'Orange'**
  String get orange;

  /// No description provided for @back.
  ///
  /// In en, this message translates to:
  /// **'Back'**
  String get back;

  /// No description provided for @minPrice.
  ///
  /// In en, this message translates to:
  /// **'Min price'**
  String get minPrice;

  /// No description provided for @maxPrice.
  ///
  /// In en, this message translates to:
  /// **'Max price'**
  String get maxPrice;

  /// No description provided for @koreanStores.
  ///
  /// In en, this message translates to:
  /// **'Korean Stores'**
  String get koreanStores;

  /// No description provided for @internationalStores.
  ///
  /// In en, this message translates to:
  /// **'International Stores'**
  String get internationalStores;

  /// No description provided for @domesticShipping.
  ///
  /// In en, this message translates to:
  /// **'Korean delivery'**
  String get domesticShipping;

  /// No description provided for @shipsToKorea.
  ///
  /// In en, this message translates to:
  /// **'Ships to Korea'**
  String get shipsToKorea;
}

class _AppLocalizationsDelegate
    extends LocalizationsDelegate<AppLocalizations> {
  const _AppLocalizationsDelegate();

  @override
  Future<AppLocalizations> load(Locale locale) {
    return SynchronousFuture<AppLocalizations>(lookupAppLocalizations(locale));
  }

  @override
  bool isSupported(Locale locale) =>
      <String>['en', 'ko'].contains(locale.languageCode);

  @override
  bool shouldReload(_AppLocalizationsDelegate old) => false;
}

AppLocalizations lookupAppLocalizations(Locale locale) {
  // Lookup logic when only language code is specified.
  switch (locale.languageCode) {
    case 'en':
      return AppLocalizationsEn();
    case 'ko':
      return AppLocalizationsKo();
  }

  throw FlutterError(
    'AppLocalizations.delegate failed to load unsupported locale "$locale". This is likely '
    'an issue with the localizations generation tool. Please file an issue '
    'on GitHub with a reproducible sample app and the gen-l10n configuration '
    'that was used.',
  );
}
