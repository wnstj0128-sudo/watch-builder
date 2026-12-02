import 'package:dio/dio.dart';
import 'package:flutter/foundation.dart';
import 'package:watch_builder/core/config/app_config.dart';

enum ApiExceptionKind {
  connection,
  timeout,
  request,
  cancelled,
  parse,
  unknown,
}

class ApiException implements Exception {
  const ApiException(this.kind, {this.statusCode, this.detail});

  final ApiExceptionKind kind;
  final int? statusCode;
  final String? detail;

  @override
  String toString() => detail ?? kind.name;
}

String _requestId() =>
    'wb-${DateTime.now().microsecondsSinceEpoch.toRadixString(16)}';

String? _apiErrorMessage(Object? data) {
  if (data is! Map<String, dynamic>) return null;
  final direct = data['detail'];
  if (direct != null) return direct.toString();
  final errors = data['errors'];
  if (errors is List && errors.isNotEmpty) {
    final first = errors.first;
    if (first is Map && first['message'] != null) {
      return first['message'].toString();
    }
  }
  return null;
}

Dio buildDio() {
  final dio = Dio(
    BaseOptions(
      baseUrl: AppConfig.apiBaseUrl,
      connectTimeout: const Duration(seconds: 10),
      receiveTimeout: const Duration(seconds: 15),
      sendTimeout: const Duration(seconds: 10),
      listFormat: ListFormat.multi,
      headers: const {'Accept': 'application/json'},
    ),
  );
  dio.interceptors.add(
    InterceptorsWrapper(
      onRequest: (options, handler) {
        final requestId = _requestId();
        options.headers['X-Request-ID'] = requestId;
        options.extra['request_id'] = requestId;
        options.extra['started_at'] = DateTime.now();
        if (kDebugMode) {
          debugPrint(
            '[WatchBuilder API] -> ${options.method} ${options.uri.path}?${options.uri.query} request_id=$requestId',
          );
        }
        handler.next(options);
      },
      onResponse: (response, handler) {
        if (kDebugMode) {
          final started = response.requestOptions.extra['started_at'];
          final latency = started is DateTime
              ? DateTime.now().difference(started).inMilliseconds
              : null;
          debugPrint(
            '[WatchBuilder API] <- ${response.statusCode} '
            '${response.requestOptions.method} ${response.requestOptions.uri.path} '
            'latency_ms=${latency ?? -1} '
            'request_id=${response.requestOptions.extra['request_id'] ?? response.headers.value('x-request-id') ?? '-'}',
          );
        }
        handler.next(response);
      },
      onError: (error, handler) {
        final status = error.response?.statusCode;
        final detail = _apiErrorMessage(error.response?.data);
        final kind = switch (error.type) {
          DioExceptionType.connectionTimeout ||
          DioExceptionType.receiveTimeout ||
          DioExceptionType.sendTimeout => ApiExceptionKind.timeout,
          DioExceptionType.connectionError => ApiExceptionKind.connection,
          DioExceptionType.cancel => ApiExceptionKind.cancelled,
          _ => ApiExceptionKind.request,
        };
        if (kDebugMode) {
          final started = error.requestOptions.extra['started_at'];
          final latency = started is DateTime
              ? DateTime.now().difference(started).inMilliseconds
              : null;
          debugPrint(
            '[WatchBuilder API] !! ${error.requestOptions.method} '
            '${error.requestOptions.uri.path} status=${status ?? '-'} '
            'kind=${kind.name} latency_ms=${latency ?? -1} '
            'request_id=${error.requestOptions.extra['request_id'] ?? '-'} '
            'message=${detail ?? error.message ?? error.type.name}',
          );
        }
        handler.reject(
          error.copyWith(
            error: ApiException(kind, statusCode: status, detail: detail),
          ),
        );
      },
    ),
  );
  if (kDebugMode) {
    debugPrint('[WatchBuilder API] baseUrl=${AppConfig.apiBaseUrl}');
  }
  return dio;
}
