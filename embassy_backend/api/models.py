import uuid
import os
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import FileExtensionValidator
from django.conf import settings


class Country(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=3, unique=True)
    embassy_access_code = models.CharField(max_length=50, blank=True)
    application_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    active = models.BooleanField(default=True)

    class Meta:
        verbose_name_plural = 'Countries'
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})"


class DocumentType(models.Model):
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class CountryDocumentRequirement(models.Model):
    APPLICANT_TYPE_CHOICES = [
        ('majeur', 'Majeur'),
        ('mineur', 'Mineur'),
    ]

    country = models.ForeignKey(Country, on_delete=models.CASCADE, related_name='document_requirements')
    applicant_type = models.CharField(max_length=10, choices=APPLICANT_TYPE_CHOICES)
    document_type = models.ForeignKey(DocumentType, on_delete=models.CASCADE)
    mandatory = models.BooleanField(default=True)
    upload_required = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ['country', 'applicant_type', 'document_type']
        ordering = ['order', 'document_type__name']

    def __str__(self):
        return f"{self.country.code} - {self.applicant_type} - {self.document_type.name}"


class Application(models.Model):
    STATUS_CHOICES = [
        ('pending', 'En attente'),
        ('approved', 'Approuvé'),
        ('rejected', 'Rejeté'),
        ('payment_verified', 'Paiement vérifié'),
        ('physical_docs_verified', 'Documents physiques vérifiés'),
        ('finalized', 'Finalisé'),
    ]

    APPLICANT_TYPE_CHOICES = [
        ('majeur', 'Majeur'),
        ('mineur', 'Mineur'),
    ]

    CIVIL_STATUS_CHOICES = [
        ('celibataire', 'Célibataire'),
        ('marie', 'Marié(e)'),
        ('divorce', 'Divorcé(e)'),
        ('veuf', 'Veuf/Veuve'),
    ]

    reference_number = models.CharField(max_length=20, unique=True, blank=True)
    applicant_type = models.CharField(max_length=10, choices=APPLICANT_TYPE_CHOICES)
    country = models.ForeignKey(Country, on_delete=models.PROTECT)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='pending')

    # Personal info
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100)
    birth_date = models.DateField()
    birth_place_village = models.CharField(max_length=100, blank=True)
    birth_place_district = models.CharField(max_length=100, blank=True)
    birth_place_territory = models.CharField(max_length=100, blank=True)
    birth_place_country = models.CharField(max_length=100)
    nationality = models.CharField(max_length=100)
    civil_status = models.CharField(max_length=20, choices=CIVIL_STATUS_CHOICES, blank=True)
    profession = models.CharField(max_length=100, blank=True)
    address = models.TextField(blank=True)
    email = models.EmailField()
    phone = models.CharField(max_length=30, blank=True)

    # Passport info
    current_passport_number = models.CharField(max_length=50, blank=True)
    current_passport_expiry = models.DateField(null=True, blank=True)

    # Status flags
    payment_verified = models.BooleanField(default=False)
    physical_documents_verified = models.BooleanField(default=False)
    rejection_reason = models.TextField(blank=True)
    staff_notes = models.TextField(blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.reference_number} - {self.first_name} {self.last_name}"

    def save(self, *args, **kwargs):
        if not self.reference_number:
            self.reference_number = self.generate_reference()
        super().save(*args, **kwargs)

    @staticmethod
    def generate_reference():
        import random
        import string
        prefix = 'EMB'
        suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
        ref = f"{prefix}{suffix}"
        while Application.objects.filter(reference_number=ref).exists():
            suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=8))
            ref = f"{prefix}{suffix}"
        return ref


class FamilyMember(models.Model):
    RELATION_CHOICES = [
        ('pere', 'Père'),
        ('mere', 'Mère'),
        ('grand_pere_paternel', 'Grand-père paternel'),
        ('grand_mere_paternelle', 'Grand-mère paternelle'),
        ('grand_pere_maternel', 'Grand-père maternel'),
        ('grand_mere_maternelle', 'Grand-mère maternelle'),
    ]

    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name='family_members')
    relation_type = models.CharField(max_length=30, choices=RELATION_CHOICES)
    first_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    last_name = models.CharField(max_length=100)
    birth_date = models.DateField()
    birth_place_village = models.CharField(max_length=100, blank=True)
    birth_place_district = models.CharField(max_length=100, blank=True)
    birth_place_territory = models.CharField(max_length=100, blank=True)
    birth_place_country = models.CharField(max_length=100)
    nationality = models.CharField(max_length=100)
    is_deceased = models.BooleanField(default=False)

    class Meta:
        unique_together = ['application', 'relation_type']

    def __str__(self):
        return f"{self.get_relation_type_display()} de {self.application.reference_number}"


def upload_path(instance, filename):
    ext = filename.split('.')[-1]
    new_name = f"{uuid.uuid4()}.{ext}"
    return os.path.join('documents', instance.application.reference_number, new_name)


class UploadedDocument(models.Model):
    application = models.ForeignKey(Application, on_delete=models.CASCADE, related_name='uploaded_documents')
    document_type = models.ForeignKey(DocumentType, on_delete=models.PROTECT)
    file = models.FileField(
        upload_to=upload_path,
        validators=[FileExtensionValidator(allowed_extensions=['pdf'])]
    )
    original_filename = models.CharField(max_length=255, blank=True)
    file_size = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.document_type.name} - {self.application.reference_number}"

    def save(self, *args, **kwargs):
        if self.file and not self.file_size:
            self.file_size = self.file.size
        super().save(*args, **kwargs)


class OTPVerification(models.Model):
    email = models.EmailField()
    otp_code = models.CharField(max_length=6)
    application_ref = models.CharField(max_length=20, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"OTP for {self.email}"

    def is_valid(self):
        from django.utils import timezone
        return not self.used and self.expires_at > timezone.now()


class AdminUser(AbstractUser):
    ROLE_CHOICES = [
        ('admin', 'Administrateur'),
        ('staff', 'Personnel'),
    ]

    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default='staff')
    country = models.ForeignKey(Country, on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    @property
    def is_admin(self):
        return self.role == 'admin'


class APIKey(models.Model):
    key = models.CharField(max_length=64, unique=True)
    country = models.ForeignKey(Country, on_delete=models.CASCADE, null=True, blank=True)
    name = models.CharField(max_length=100)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {'Active' if self.active else 'Inactive'}"

    def save(self, *args, **kwargs):
        if not self.key:
            import secrets
            self.key = secrets.token_urlsafe(48)
        super().save(*args, **kwargs)
