import random
import string
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone
from django.db.models import Q

from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.authtoken.models import Token

from .models import (
    Country, DocumentType, CountryDocumentRequirement,
    Application, UploadedDocument, OTPVerification, APIKey
)
from .serializers import (
    CountrySerializer, CountryAdminSerializer,
    DocumentTypeSerializer,
    CountryDocumentRequirementSerializer, CountryDocumentRequirementWriteSerializer,
    ApplicationCreateSerializer, ApplicationListSerializer, ApplicationDetailSerializer,
    DocumentUploadSerializer,
    OTPRequestSerializer, OTPVerifySerializer,
    APIKeySerializer, ApplicationStatusUpdateSerializer,
    UploadedDocumentSerializer,
)
from .permissions import IsAdminUser, IsAdminOrStaff, IsAdminOrStaffForCountry


# ─────────────────────────────────────────────────────────────────
# Public endpoints
# ─────────────────────────────────────────────────────────────────

class CountryListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    queryset = Country.objects.filter(active=True)
    serializer_class = CountrySerializer


class RequiredDocumentsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        country_code = request.query_params.get('country')
        applicant_type = request.query_params.get('type')

        if not country_code or not applicant_type:
            return Response(
                {'error': 'Les paramètres country et type sont requis.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        if applicant_type not in ('majeur', 'mineur'):
            return Response(
                {'error': 'Le type doit être majeur ou mineur.'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            country = Country.objects.get(code=country_code.upper(), active=True)
        except Country.DoesNotExist:
            return Response({'error': 'Pays non trouvé.'}, status=status.HTTP_404_NOT_FOUND)

        reqs = CountryDocumentRequirement.objects.filter(
            country=country,
            applicant_type=applicant_type,
            active=True,
            document_type__active=True
        ).select_related('document_type')

        serializer = CountryDocumentRequirementSerializer(reqs, many=True)
        return Response(serializer.data)


class ApplicationCreateView(generics.CreateAPIView):
    permission_classes = [AllowAny]
    serializer_class = ApplicationCreateSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = serializer.save()
        return Response(
            {
                'reference_number': application.reference_number,
                'message': 'Demande créée avec succès. Veuillez uploader vos documents.',
                'application_id': application.id,
            },
            status=status.HTTP_201_CREATED
        )


class DocumentUploadView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = DocumentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doc = serializer.save()
        return Response(
            UploadedDocumentSerializer(doc, context={'request': request}).data,
            status=status.HTTP_201_CREATED
        )


class ApplicationFinalizeView(APIView):
    """Validate mandatory docs are uploaded, then mark application as submitted."""
    permission_classes = [AllowAny]

    def post(self, request, pk):
        try:
            application = Application.objects.get(pk=pk, status='pending')
        except Application.DoesNotExist:
            return Response({'error': 'Demande non trouvée.'}, status=status.HTTP_404_NOT_FOUND)

        # Check mandatory uploadable docs
        required = CountryDocumentRequirement.objects.filter(
            country=application.country,
            applicant_type=application.applicant_type,
            mandatory=True,
            upload_required=True,
            active=True,
        ).values_list('document_type_id', flat=True)

        uploaded = application.uploaded_documents.values_list('document_type_id', flat=True)
        missing = set(required) - set(uploaded)

        if missing:
            missing_names = DocumentType.objects.filter(id__in=missing).values_list('name', flat=True)
            return Response(
                {'error': 'Documents obligatoires manquants.', 'missing': list(missing_names)},
                status=status.HTTP_400_BAD_REQUEST
            )

        # Send confirmation email
        try:
            send_mail(
                subject='Confirmation de votre préinscription',
                message=f"""Bonjour {application.first_name} {application.last_name},

Votre demande de préinscription a été soumise avec succès.

Numéro de référence: {application.reference_number}

Veuillez conserver ce numéro pour le suivi de votre dossier.

Cordialement,
L'Ambassade""",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[application.email],
                fail_silently=True,
            )
        except Exception:
            pass

        return Response({
            'reference_number': application.reference_number,
            'message': 'Votre dossier a été soumis avec succès.',
        })


# ─────────────────────────────────────────────────────────────────
# OTP Status Check
# ─────────────────────────────────────────────────────────────────

class OTPRequestView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        # Find matching applications
        qs = Application.objects.filter(
            first_name__iexact=data['first_name'],
            last_name__iexact=data['last_name'],
            email=data['email'],
        )
        if data.get('middle_name'):
            qs = qs.filter(middle_name__iexact=data['middle_name'])

        if not qs.exists():
            return Response(
                {'error': 'Aucune demande trouvée avec ces informations.'},
                status=status.HTTP_404_NOT_FOUND
            )

        # Delete old OTPs
        OTPVerification.objects.filter(email=data['email'], used=False).delete()

        # Generate OTP
        otp_code = ''.join(random.choices(string.digits, k=6))
        expires_at = timezone.now() + timedelta(minutes=settings.OTP_EXPIRY_MINUTES)

        OTPVerification.objects.create(
            email=data['email'],
            otp_code=otp_code,
            expires_at=expires_at,
        )

        try:
            send_mail(
                subject='Code de vérification',
                message=f"""Votre code de vérification est: {otp_code}

Ce code expire dans {settings.OTP_EXPIRY_MINUTES} minutes.""",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[data['email']],
                fail_silently=False,
            )
        except Exception as e:
            return Response(
                {'error': "Impossible d'envoyer l'email. Veuillez réessayer."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        return Response({'message': 'Code OTP envoyé à votre adresse email.'})


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            otp = OTPVerification.objects.filter(
                email=data['email'],
                otp_code=data['otp_code'],
                used=False
            ).latest('created_at')
        except OTPVerification.DoesNotExist:
            return Response({'error': 'Code OTP invalide.'}, status=status.HTTP_400_BAD_REQUEST)

        if not otp.is_valid():
            return Response({'error': 'Code OTP expiré.'}, status=status.HTTP_400_BAD_REQUEST)

        otp.used = True
        otp.save()

        # Return applications
        applications = Application.objects.filter(email=data['email']).order_by('-created_at')
        serializer = ApplicationListSerializer(applications, many=True)
        return Response({'applications': serializer.data})


# ─────────────────────────────────────────────────────────────────
# Admin Authentication
# ─────────────────────────────────────────────────────────────────

class AdminLoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        from django.contrib.auth import authenticate
        username = request.data.get('username')
        password = request.data.get('password')

        user = authenticate(username=username, password=password)
        if not user:
            return Response({'error': 'Identifiants invalides.'}, status=status.HTTP_401_UNAUTHORIZED)

        if user.role not in ('admin', 'staff'):
            return Response({'error': 'Accès refusé.'}, status=status.HTTP_403_FORBIDDEN)

        token, _ = Token.objects.get_or_create(user=user)
        return Response({
            'token': token.key,
            'user': {
                'id': user.id,
                'username': user.username,
                'email': user.email,
                'role': user.role,
                'country': user.country_id,
                'country_name': user.country.name if user.country else None,
            }
        })


# ─────────────────────────────────────────────────────────────────
# Admin Application Management
# ─────────────────────────────────────────────────────────────────

class AdminApplicationListView(generics.ListAPIView):
    permission_classes = [IsAdminOrStaff]
    serializer_class = ApplicationListSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Application.objects.select_related('country').prefetch_related('uploaded_documents')

        if user.role == 'staff' and user.country:
            qs = qs.filter(country=user.country)

        # Filters
        status_filter = self.request.query_params.get('status')
        country_filter = self.request.query_params.get('country')
        search = self.request.query_params.get('search')

        if status_filter:
            qs = qs.filter(status=status_filter)
        if country_filter and user.role == 'admin':
            qs = qs.filter(country__code=country_filter)
        if search:
            qs = qs.filter(
                Q(reference_number__icontains=search) |
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search) |
                Q(email__icontains=search)
            )
        return qs


class AdminApplicationDetailView(generics.RetrieveAPIView):
    permission_classes = [IsAdminOrStaffForCountry]
    serializer_class = ApplicationDetailSerializer

    def get_queryset(self):
        user = self.request.user
        qs = Application.objects.all()
        if user.role == 'staff' and user.country:
            qs = qs.filter(country=user.country)
        return qs


class AdminApplicationActionView(APIView):
    permission_classes = [IsAdminOrStaffForCountry]

    def _get_application(self, pk, user):
        try:
            app = Application.objects.get(pk=pk)
        except Application.DoesNotExist:
            return None, Response({'error': 'Demande non trouvée.'}, status=status.HTTP_404_NOT_FOUND)
        if user.role == 'staff' and user.country and app.country != user.country:
            return None, Response({'error': 'Accès refusé.'}, status=status.HTTP_403_FORBIDDEN)
        return app, None

    def post(self, request, pk, action):
        app, err = self._get_application(pk, request.user)
        if err:
            return err

        serializer = ApplicationStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        action_map = {
            'approve': ('approved', 'Approuvé'),
            'reject': ('rejected', 'Rejeté'),
            'mark-payment': ('payment_verified', 'Paiement vérifié'),
            'mark-physical': ('physical_docs_verified', 'Documents physiques vérifiés'),
            'finalize': ('finalized', 'Finalisé'),
        }

        if action not in action_map:
            return Response({'error': 'Action invalide.'}, status=status.HTTP_400_BAD_REQUEST)

        new_status, label = action_map[action]

        if action == 'reject':
            app.rejection_reason = serializer.validated_data.get('reason', '')
        if action in ('approve', 'reject'):
            app.status = new_status
        elif action == 'mark-payment':
            app.payment_verified = True
            app.status = 'payment_verified'
        elif action == 'mark-physical':
            app.physical_documents_verified = True
            app.status = 'physical_docs_verified'
        elif action == 'finalize':
            app.status = 'finalized'

        if serializer.validated_data.get('notes'):
            app.staff_notes = serializer.validated_data['notes']

        app.save()

        # Notify applicant
        try:
            send_mail(
                subject=f'Mise à jour de votre dossier - {app.reference_number}',
                message=f"""Bonjour {app.first_name} {app.last_name},

Le statut de votre dossier {app.reference_number} a été mis à jour: {label}

{f"Motif: {app.rejection_reason}" if action == 'reject' and app.rejection_reason else ""}

Cordialement,
L'Ambassade""",
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[app.email],
                fail_silently=True,
            )
        except Exception:
            pass

        return Response({'message': f'Statut mis à jour: {label}', 'status': new_status})


class AdminViewDocumentView(APIView):
    permission_classes = [IsAdminOrStaff]

    def get(self, request, pk):
        try:
            doc = UploadedDocument.objects.select_related('application__country').get(pk=pk)
        except UploadedDocument.DoesNotExist:
            return Response({'error': 'Document non trouvé.'}, status=status.HTTP_404_NOT_FOUND)

        user = request.user
        if user.role == 'staff' and user.country and doc.application.country != user.country:
            return Response({'error': 'Accès refusé.'}, status=status.HTTP_403_FORBIDDEN)

        return Response(UploadedDocumentSerializer(doc, context={'request': request}).data)


# ─────────────────────────────────────────────────────────────────
# Admin Document Management
# ─────────────────────────────────────────────────────────────────

class DocumentTypeViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = DocumentTypeSerializer
    queryset = DocumentType.objects.all()


class CountryDocumentConfigViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]

    def get_serializer_class(self):
        if self.action in ('create', 'update', 'partial_update'):
            return CountryDocumentRequirementWriteSerializer
        return CountryDocumentRequirementSerializer

    def get_queryset(self):
        qs = CountryDocumentRequirement.objects.select_related('country', 'document_type')
        country = self.request.query_params.get('country')
        applicant_type = self.request.query_params.get('type')
        if country:
            qs = qs.filter(country__code=country)
        if applicant_type:
            qs = qs.filter(applicant_type=applicant_type)
        return qs


# ─────────────────────────────────────────────────────────────────
# Admin Country & Settings Management
# ─────────────────────────────────────────────────────────────────

class CountryViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = CountryAdminSerializer
    queryset = Country.objects.all()


class APIKeyViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminUser]
    serializer_class = APIKeySerializer
    queryset = APIKey.objects.select_related('country').all()
