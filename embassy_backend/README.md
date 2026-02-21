# Embassy Pre-Registration System

## Architecture
- **Backend**: Django REST Framework → Render.com
- **Frontend**: Vanilla HTML/CSS/JS → Vercel
- **Database**: PostgreSQL (Render managed)
- **Storage**: Local (dev) or AWS S3 (prod)

---

## Backend Deployment (Render)

### 1. Create PostgreSQL Database on Render
- Go to Render Dashboard → New → PostgreSQL
- Note the connection string values

### 2. Deploy Web Service
- New → Web Service → Connect GitHub repo
- **Root Directory**: `embassy_backend`
- **Build Command**: 
  ```
  pip install -r requirements.txt && python manage.py collectstatic --noinput && python manage.py migrate
  ```
- **Start Command**: 
  ```
  gunicorn embassy.wsgi:application --bind 0.0.0.0:$PORT --workers 2 --timeout 120
  ```

### 3. Environment Variables (set in Render dashboard)
```
SECRET_KEY=<generate random 50 char string>
DEBUG=False
ALLOWED_HOSTS=your-service.onrender.com
DB_NAME=<from Render PostgreSQL>
DB_USER=<from Render PostgreSQL>
DB_PASSWORD=<from Render PostgreSQL>
DB_HOST=<from Render PostgreSQL>
DB_PORT=5432
CORS_ALLOWED_ORIGINS=https://your-app.vercel.app
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your@gmail.com
EMAIL_HOST_PASSWORD=<gmail app password>
DEFAULT_FROM_EMAIL=noreply@embassy.gov
DJANGO_SETTINGS_MODULE=embassy.settings
```

### 4. Create Admin User (after first deploy)
```bash
# Via Render Shell tab:
python manage.py createsuperuser
# Then set role to 'admin' via Django admin at /django-admin/
```

### 5. Seed Initial Data (optional)
```bash
python manage.py shell
>>> from api.models import Country, DocumentType
>>> Country.objects.create(name="République Démocratique du Congo", code="COD", application_fee=150)
>>> DocumentType.objects.create(name="Acte de naissance", active=True)
```

---

## Frontend Deployment (Vercel)

### 1. Install Vercel CLI
```bash
npm i -g vercel
```

### 2. Configure API URL
Edit `embassy_frontend/js/config.js`:
```js
const CONFIG = {
  API_BASE: 'https://your-backend.onrender.com/api',
};
```

### 3. Deploy
```bash
cd embassy_frontend
vercel --prod
```

Or connect GitHub repo to Vercel for auto-deploy.

---

## API Documentation

### Public Endpoints (no auth)
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/countries/ | List active countries |
| GET | /api/documents/required/?country=COD&type=majeur | Required docs |
| POST | /api/applications/ | Create application |
| POST | /api/applications/{id}/finalize/ | Finalize after upload |
| POST | /api/upload-document/ | Upload PDF document |
| POST | /api/status/request-otp/ | Request OTP |
| POST | /api/status/verify-otp/ | Verify OTP + get status |

### Admin Endpoints (Token auth required)
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/admin/login/ | Get auth token |
| GET | /api/admin/applications/ | List applications |
| GET | /api/admin/applications/{id}/ | Application detail |
| POST | /api/admin/application/{id}/approve/ | Approve |
| POST | /api/admin/application/{id}/reject/ | Reject |
| POST | /api/admin/application/{id}/mark-payment/ | Mark payment |
| POST | /api/admin/application/{id}/mark-physical/ | Mark docs verified |
| POST | /api/admin/application/{id}/finalize/ | Finalize |
| GET/POST | /api/admin/document-types/ | Manage doc types |
| GET/POST | /api/admin/country-document-config/ | Manage doc configs |
| PATCH | /api/admin/country-document-config/{id}/ | Update config |
| GET/POST | /api/admin/countries/ | Manage countries |
| GET/POST | /api/admin/api-keys/ | Manage API keys |

### Example Requests

**Create Application:**
```json
POST /api/applications/
{
  "applicant_type": "majeur",
  "country": "COD",
  "first_name": "Jean",
  "last_name": "Mutombo",
  "birth_date": "1990-05-15",
  "birth_place_country": "RDC",
  "nationality": "Congolaise",
  "email": "jean@exemple.com",
  "family_members": [
    {
      "relation_type": "pere",
      "first_name": "Pierre",
      "last_name": "Mutombo",
      "birth_date": "1960-01-01",
      "birth_place_country": "RDC",
      "nationality": "Congolaise",
      "is_deceased": false
    }
  ]
}
```

**Upload Document:**
```
POST /api/upload-document/
Content-Type: multipart/form-data
application=1
document_type=3
file=<pdf_file>
```

**Admin Login:**
```json
POST /api/admin/login/
{"username": "admin", "password": "password"}
→ {"token": "abc123...", "user": {...}}
```

---

## File Structure
```
embassy_backend/
├── embassy/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── api/
│   ├── models.py
│   ├── serializers.py
│   ├── views.py
│   ├── urls.py
│   ├── permissions.py
│   └── admin.py
├── requirements.txt
├── Procfile
├── render.yaml
└── .env.example

embassy_frontend/
├── index.html          ← Main application form
├── css/styles.css
├── js/
│   ├── config.js       ← API base URL
│   ├── api.js          ← All API calls
│   └── admin-layout.js ← Admin shared components
├── pages/
│   ├── status.html     ← OTP status check
│   └── admin/
│       ├── login.html
│       ├── dashboard.html
│       ├── applications.html
│       ├── application-detail.html
│       ├── documents.html
│       ├── countries.html
│       └── apikeys.html
└── vercel.json
```

## Security Notes
- Admin login at `/pages/admin/login.html` (linked via hidden footer link)
- Tokens stored in `localStorage` (admin only)
- CORS restricted to Vercel domain
- PDF files only, max 10MB
- OTP expires in 5 minutes, deleted after use
- Staff users scoped to their assigned country
