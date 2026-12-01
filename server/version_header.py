"""Optional program version sent by clients and the delivery service."""
import re

PATTERN = re.compile(r'[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}')


def client_version(request):
    """None when absent or malformed; it never makes a request fail."""
    value = request.headers.get('x-tracer-version', '')
    return value if len(value) <= 20 and PATTERN.fullmatch(value) else None
