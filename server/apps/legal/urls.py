from django.urls import path

from .views import DocumentView, PastVersionView

urlpatterns = [
    path('<slug:document>/', DocumentView.as_view(), name='legal-document'),
    path('<slug:document>/versions/<int:number>/', PastVersionView.as_view(), name='legal-document-version'),
]
