// api.js - Centralized API service
const API = {
  base: () => window.CONFIG.API_BASE,

  headers(auth = false) {
    const h = { 'Content-Type': 'application/json' };
    if (auth) {
      const token = localStorage.getItem('admin_token');
      if (token) h['Authorization'] = `Token ${token}`;
    }
    return h;
  },

  async get(endpoint, auth = false) {
    const res = await fetch(`${this.base()}${endpoint}`, {
      headers: this.headers(auth),
    });
    if (!res.ok) throw await res.json();
    return res.json();
  },

  async post(endpoint, data, auth = false) {
    const res = await fetch(`${this.base()}${endpoint}`, {
      method: 'POST',
      headers: this.headers(auth),
      body: JSON.stringify(data),
    });
    const json = await res.json();
    if (!res.ok) throw json;
    return json;
  },

  async patch(endpoint, data, auth = false) {
    const res = await fetch(`${this.base()}${endpoint}`, {
      method: 'PATCH',
      headers: this.headers(auth),
      body: JSON.stringify(data),
    });
    const json = await res.json();
    if (!res.ok) throw json;
    return json;
  },

  async uploadFile(endpoint, formData, auth = false) {
    const headers = {};
    if (auth) {
      const token = localStorage.getItem('admin_token');
      if (token) headers['Authorization'] = `Token ${token}`;
    }
    const res = await fetch(`${this.base()}${endpoint}`, {
      method: 'POST',
      headers,
      body: formData,
    });
    const json = await res.json();
    if (!res.ok) throw json;
    return json;
  },

  // Specific API methods
  async getCountries() {
    return this.get('/countries/');
  },

  async getRequiredDocuments(countryCode, type) {
    return this.get(`/documents/required/?country=${countryCode}&type=${type}`);
  },

  async createApplication(data) {
    return this.post('/applications/', data);
  },

  async finalizeApplication(appId) {
    return this.post(`/applications/${appId}/finalize/`, {});
  },

  async uploadDocument(appId, documentTypeId, file, onProgress) {
    return new Promise((resolve, reject) => {
      const formData = new FormData();
      formData.append('application', appId);
      formData.append('document_type', documentTypeId);
      formData.append('file', file);

      const xhr = new XMLHttpRequest();
      xhr.open('POST', `${this.base()}/upload-document/`);

      xhr.upload.addEventListener('progress', (e) => {
        if (e.lengthComputable && onProgress) {
          onProgress(Math.round((e.loaded / e.total) * 100));
        }
      });

      xhr.addEventListener('load', () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          resolve(JSON.parse(xhr.responseText));
        } else {
          reject(JSON.parse(xhr.responseText));
        }
      });

      xhr.addEventListener('error', () => reject({ error: 'Erreur réseau' }));
      xhr.send(formData);
    });
  },

  async requestOTP(data) {
    return this.post('/status/request-otp/', data);
  },

  async verifyOTP(email, otp_code) {
    return this.post('/status/verify-otp/', { email, otp_code });
  },

  // Admin
  async adminLogin(username, password) {
    return this.post('/admin/login/', { username, password });
  },

  async getApplications(params = {}) {
    const query = new URLSearchParams(params).toString();
    return this.get(`/admin/applications/${query ? '?' + query : ''}`, true);
  },

  async getApplicationDetail(id) {
    return this.get(`/admin/applications/${id}/`, true);
  },

  async applicationAction(id, action, data = {}) {
    return this.post(`/admin/application/${id}/${action}/`, data, true);
  },

  async getDocumentTypes() {
    return this.get('/admin/document-types/', true);
  },

  async createDocumentType(data) {
    return this.post('/admin/document-types/', data, true);
  },

  async getDocumentConfigs(country, type) {
    let q = '';
    if (country) q += `country=${country}&`;
    if (type) q += `type=${type}`;
    return this.get(`/admin/country-document-config/?${q}`, true);
  },

  async createDocumentConfig(data) {
    return this.post('/admin/country-document-config/', data, true);
  },

  async updateDocumentConfig(id, data) {
    return this.patch(`/admin/country-document-config/${id}/`, data, true);
  },

  async getAdminCountries() {
    return this.get('/admin/countries/', true);
  },

  async updateCountry(id, data) {
    return this.patch(`/admin/countries/${id}/`, data, true);
  },

  async getAPIKeys() {
    return this.get('/admin/api-keys/', true);
  },

  async createAPIKey(data) {
    return this.post('/admin/api-keys/', data, true);
  },
};

window.API = API;
