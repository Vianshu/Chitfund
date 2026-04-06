def custom_preprocessing_hook(endpoints):
    """
    Maps API endpoints to Swagger tag groups based on URL path prefix.
    """
    TAG_MAP = {
        '/api/v1/auth/':      'Authentication',
        '/api/v1/chitfunds/': 'Chit Funds',
        '/api/v1/rounds/':    'Rounds',
        '/api/v1/payments/':  'Payments',
        '/api/v1/analytics/': 'Analytics',
    }

    tagged = []
    for path, path_regex, method, callback in endpoints:
        for prefix, tag in TAG_MAP.items():
            if path.startswith(prefix):
                # Override the callback's schema tags
                if hasattr(callback, 'cls'):
                    if not hasattr(callback.cls, '_spectacular_tags'):
                        callback.cls._spectacular_tags = [tag]
                break
        tagged.append((path, path_regex, method, callback))
    return tagged


def custom_postprocessing_hook(result, generator, request, public):
    """
    Applies tags to operations based on URL path prefix after schema generation.
    """
    TAG_MAP = {
        '/api/v1/auth/':      'Authentication',
        '/api/v1/chitfunds/': 'Chit Funds',
        '/api/v1/rounds/':    'Rounds',
        '/api/v1/payments/':  'Payments',
        '/api/v1/analytics/': 'Analytics',
    }

    for path, methods in result.get('paths', {}).items():
        for prefix, tag in TAG_MAP.items():
            if path.startswith(prefix):
                for method in methods.values():
                    if isinstance(method, dict):
                        method['tags'] = [tag]
                break
    return result
