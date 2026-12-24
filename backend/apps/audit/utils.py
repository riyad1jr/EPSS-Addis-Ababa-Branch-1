from .models import AuditLog


def get_client_ip(request):
    if not request:
        return None
    xff = request.META.get('HTTP_X_FORWARDED_FOR')
    if xff:
        return xff.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def log_audit(request, action, entity_type='', entity_id=None, details=None, user=None):
    u = user
    if u is None and request is not None:
        u = getattr(request, 'user', None)
        if u is not None and not getattr(u, 'is_authenticated', False):
            u = None
    return AuditLog.objects.create(
        user=u,
        action=action,
        entity_type=entity_type or '',
        entity_id=str(entity_id) if entity_id is not None else None,
        details=details or {},
        ip_address=get_client_ip(request) if request else None,
        user_agent=(request.META.get('HTTP_USER_AGENT', '')[:1000] if request else ''),
    )
