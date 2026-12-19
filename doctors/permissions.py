from rest_framework import permissions


class IsCreatorOrReadOnly(permissions.BasePermission):
    """
    Any authenticated user may read (list/retrieve) any doctor record.
    Only the user who created a doctor record may update, partially
    update or delete it. No staff/superuser bypass is implemented.
    """

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.created_by_id == request.user.id
