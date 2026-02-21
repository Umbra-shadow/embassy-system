from rest_framework import serializers
from django.conf import settings
from .models import (
    Country, DocumentType, CountryDocumentRequirement,
    Application, FamilyMember, UploadedDocument, APIKey
)


class CountrySerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = ['id', 'name', 'code', 'application_fee']


class CountryAdminSerializer(serializers.ModelSerializer):
    class Meta:
        model = Country
        fields = '__all__'


class DocumentTypeSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentType
        fields = ['id', 'name', 'description', 'active']


class CountryDocumentRequirementSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='document_type.id', read_only=True)
    name = serializers.CharField(source='document_type.name', read_only=True)
    description = serializers.CharField(source='document_type.description', read_only=True)

    class Meta:
        model = CountryDocumentRequirement
        fields = ['id', 'name', 'description', 'mandatory', 'upload_required', 'order']


class CountryDocumentRequirementWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = CountryDocumentRequirement
        fields = '__all__'


class FamilyMemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = FamilyMember
        exclude = ['application']


class UploadedDocumentSerializer(serializers.ModelSerializer):
    document_type_name = serializers.CharField(source='document_type.name', read_only=True)
    file_url = serializers.SerializerMethodField()

    class Meta:
        model = UploadedDocument
        fields = ['id', 'document_type', 'document_type_name', 'file_url', 'original_filename', 'file_size', 'uploaded_at']

    def get_file_url(self, obj):
        request = self.context.get('request')
        if obj.file and request:
            return request.build_absolute_uri(obj.file.url)
        return None


class ApplicationCreateSerializer(serializers.ModelSerializer):
    family_members = FamilyMemberSerializer(many=True)

    class Meta:
        model = Application
        fields = [
            'applicant_type', 'country',
            'first_name', 'middle_name', 'last_name',
            'birth_date', 'birth_place_village', 'birth_place_district',
            'birth_place_territory', 'birth_place_country', 'nationality',
            'civil_status', 'profession', 'address', 'email', 'phone',
            'current_passport_number', 'current_passport_expiry',
            'family_members',
        ]

    def validate_country(self, value):
        if not value.active:
            raise serializers.ValidationError("Ce pays n'est pas disponible.")
        return value

    def validate(self, attrs):
        country = attrs.get('country')
        applicant_type = attrs.get('applicant_type')

        # Check mandatory uploaded docs will be handled in view after file upload
        # (two-step: create application, then upload docs, then finalize)
        return attrs

    def create(self, validated_data):
        family_members_data = validated_data.pop('family_members', [])
        application = Application.objects.create(**validated_data)
        for fm_data in family_members_data:
            FamilyMember.objects.create(application=application, **fm_data)
        return application


class ApplicationListSerializer(serializers.ModelSerializer):
    country_name = serializers.CharField(source='country.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    uploaded_count = serializers.IntegerField(source='uploaded_documents.count', read_only=True)

    class Meta:
        model = Application
        fields = [
            'id', 'reference_number', 'applicant_type', 'country', 'country_name',
            'first_name', 'middle_name', 'last_name', 'email',
            'status', 'status_display', 'payment_verified', 'physical_documents_verified',
            'uploaded_count', 'created_at', 'updated_at',
        ]


class ApplicationDetailSerializer(serializers.ModelSerializer):
    country_name = serializers.CharField(source='country.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    family_members = FamilyMemberSerializer(many=True, read_only=True)
    uploaded_documents = UploadedDocumentSerializer(many=True, read_only=True)

    class Meta:
        model = Application
        fields = '__all__'


class DocumentUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = UploadedDocument
        fields = ['application', 'document_type', 'file']

    def validate_file(self, value):
        if not value.name.lower().endswith('.pdf'):
            raise serializers.ValidationError("Seuls les fichiers PDF sont acceptés.")
        max_size = getattr(settings, 'MAX_UPLOAD_SIZE', 10 * 1024 * 1024)
        if value.size > max_size:
            raise serializers.ValidationError(f"La taille maximale est {max_size // (1024*1024)}MB.")
        return value

    def validate(self, attrs):
        app = attrs['application']
        doc_type = attrs['document_type']
        country = app.country
        applicant_type = app.applicant_type

        try:
            req = CountryDocumentRequirement.objects.get(
                country=country,
                applicant_type=applicant_type,
                document_type=doc_type,
                active=True
            )
            if not req.upload_required:
                raise serializers.ValidationError("Ce document ne nécessite pas d'upload.")
        except CountryDocumentRequirement.DoesNotExist:
            raise serializers.ValidationError("Ce document n'est pas requis pour cette demande.")

        return attrs

    def create(self, validated_data):
        file = validated_data['file']
        # Replace existing upload for same doc type
        UploadedDocument.objects.filter(
            application=validated_data['application'],
            document_type=validated_data['document_type']
        ).delete()

        doc = UploadedDocument(
            application=validated_data['application'],
            document_type=validated_data['document_type'],
            file=file,
            original_filename=file.name,
            file_size=file.size,
        )
        doc.save()
        return doc


class OTPRequestSerializer(serializers.Serializer):
    first_name = serializers.CharField()
    middle_name = serializers.CharField(required=False, allow_blank=True)
    last_name = serializers.CharField()
    email = serializers.EmailField()


class OTPVerifySerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp_code = serializers.CharField(max_length=6, min_length=6)


class APIKeySerializer(serializers.ModelSerializer):
    class Meta:
        model = APIKey
        fields = ['id', 'name', 'country', 'active', 'created_at', 'key']
        read_only_fields = ['key', 'created_at']


class ApplicationStatusUpdateSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
