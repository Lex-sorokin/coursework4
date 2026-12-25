from django.core.exceptions import PermissionDenied

class OwnerRequiredMixin:
    """Разрешает доступ только владельцу объекта."""
    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if obj.owner != self.request.user:
            raise PermissionDenied('У вас нет прав на изменение или удаление чужих данных.')
        return obj
