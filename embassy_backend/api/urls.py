from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'admin/document-types', views.DocumentTypeViewSet, basename='document-types')
router.register(r'admin/country-document-config', views.CountryDocumentConfigViewSet, basename='country-doc-config')
router.register(r'admin/countries', views.CountryViewSet, basename='admin-countries')
router.register(r'admin/api-keys', views.APIKeyViewSet, basename='api-keys')

urlpatterns = [
    # Public
    path('countries/', views.CountryListView.as_view(), name='countries'),
    path('documents/required/', views.RequiredDocumentsView.as_view(), name='required-documents'),
    path('applications/', views.ApplicationCreateView.as_view(), name='application-create'),
    path('applications/<int:pk>/finalize/', views.ApplicationFinalizeView.as_view(), name='application-finalize'),
    path('upload-document/', views.DocumentUploadView.as_view(), name='upload-document'),

    # OTP Status
    path('status/request-otp/', views.OTPRequestView.as_view(), name='otp-request'),
    path('status/verify-otp/', views.OTPVerifyView.as_view(), name='otp-verify'),

    # Admin Auth
    path('admin/login/', views.AdminLoginView.as_view(), name='admin-login'),

    # Admin Applications
    path('admin/applications/', views.AdminApplicationListView.as_view(), name='admin-applications'),
    path('admin/applications/<int:pk>/', views.AdminApplicationDetailView.as_view(), name='admin-application-detail'),
    path('admin/application/<int:pk>/<str:action>/', views.AdminApplicationActionView.as_view(), name='admin-application-action'),
    path('admin/documents/<int:pk>/', views.AdminViewDocumentView.as_view(), name='admin-view-document'),

    # Router
    path('', include(router.urls)),
]
