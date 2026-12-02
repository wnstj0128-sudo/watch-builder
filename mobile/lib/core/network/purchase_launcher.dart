import 'package:url_launcher/url_launcher.dart';

typedef ExternalUrlLauncher = Future<bool> Function(Uri uri, LaunchMode mode);

Future<bool> openPurchaseUrl(
  String? value, {
  ExternalUrlLauncher? launcher,
}) async {
  final uri = Uri.tryParse(value ?? '');
  if (uri == null ||
      !{'http', 'https'}.contains(uri.scheme) ||
      uri.host.isEmpty ||
      uri.userInfo.isNotEmpty) {
    return false;
  }
  try {
    if (launcher != null) {
      return await launcher(uri, LaunchMode.externalApplication);
    }
    return await launchUrl(uri, mode: LaunchMode.externalApplication);
  } catch (_) {
    return false;
  }
}
