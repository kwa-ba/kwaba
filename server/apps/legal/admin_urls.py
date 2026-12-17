from django.urls import path

from .admin_views import (
    DraftAdminView,
    LegalDocumentAdminView,
    LegalDocumentsAdminView,
    PreviewAdminView,
    PublishAdminView,
    VersionAdminView,
)

urlpatterns = [
    path('', LegalDocumentsAdminView.as_view(), name='admin-legal-documents'),
    path('<slug:document>/', LegalDocumentAdminView.as_view(), name='admin-legal-document'),
    path('<slug:document>/draft/', DraftAdminView.as_view(), name='admin-legal-draft'),
    path('<slug:document>/preview/', PreviewAdminView.as_view(), name='admin-legal-preview'),
    path('<slug:document>/publish/', PublishAdminView.as_view(), name='admin-legal-publish'),
    path('<slug:document>/versions/<int:number>/', VersionAdminView.as_view(), name='admin-legal-version'),
]
