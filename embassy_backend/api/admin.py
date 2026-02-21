from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import (
    Country, DocumentType, CountryDocumentRequirement,
    Application, FamilyMember, UploadedDocument,
    OTPVerification, AdminUser, APIKey
)


@admin.register(Country)
class CountryAdmin(admin.ModelAdmin):
    list_display = ['name', 'code', 'application_fee', 'active']
    list_filter = ['active']
    search_fields = ['name', 'code']


@admin.register(DocumentType)
class DocumentTypeAdmin(admin.ModelAdmin):
    list_display = ['name', 'active', 'created_at']
    list_filter = ['active']
    search_fields = ['name']


@admin.register(CountryDocumentRequirement)
class CountryDocumentRequirementAdmin(admin.ModelAdmin):
    list_display = ['country', 'applicant_type', 'document_type', 'mandatory', 'upload_required', 'active', 'order']
    list_filter = ['country', 'applicant_type', 'mandatory', 'upload_required', 'active']
    list_editable = ['mandatory', 'upload_required', 'active', 'order']


class FamilyMemberInline(admin.TabularInline):
    model = FamilyMember
    extra = 0


class UploadedDocumentInline(admin.TabularInline):
    model = UploadedDocument
    extra = 0
    readonly_fields = ['file', 'original_filename', 'file_size', 'uploaded_at']


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = [
        'reference_number', 'first_name', 'last_name', 'applicant_type',
        'country', 'status', 'payment_verified', 'physical_documents_verified', 'created_at'
    ]
    list_filter = ['status', 'applicant_type', 'country', 'payment_verified', 'physical_documents_verified']
    search_fields = ['reference_number', 'first_name', 'last_name', 'email']
    readonly_fields = ['reference_number', 'created_at', 'updated_at']
    inlines = [FamilyMemberInline, UploadedDocumentInline]


@admin.register(AdminUser)
class AdminUserAdmin(UserAdmin):
    list_display = ['username', 'email', 'role', 'country', 'is_active']
    list_filter = ['role', 'country', 'is_active']
    fieldsets = UserAdmin.fieldsets + (
        ('Embassy Role', {'fields': ('role', 'country')}),
    )


@admin.register(OTPVerification)
class OTPVerificationAdmin(admin.ModelAdmin):
    list_display = ['email', 'created_at', 'expires_at', 'used']
    list_filter = ['used']


@admin.register(APIKey)
class APIKeyAdmin(admin.ModelAdmin):
    list_display = ['name', 'country', 'active', 'created_at']
    readonly_fields = ['key', 'created_at']
