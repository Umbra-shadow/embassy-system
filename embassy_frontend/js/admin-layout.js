// admin-layout.js - Shared admin functionality

function getUser() {
  const u = localStorage.getItem('admin_user');
  return u ? JSON.parse(u) : null;
}

function requireAuth() {
  const token = localStorage.getItem('admin_token');
  if (!token) {
    window.location.href = 'login.html';
    return null;
  }
  return getUser();
}

function logout() {
  localStorage.removeItem('admin_token');
  localStorage.removeItem('admin_user');
  window.location.href = 'login.html';
}

function renderAdminHeader(activePage) {
  const user = getUser();
  const isAdmin = user && user.role === 'admin';

  const navItems = [
    { id: 'dashboard', label: '📊 Tableau de bord', href: 'dashboard.html' },
    { id: 'applications', label: '📋 Demandes', href: 'applications.html' },
    ...(isAdmin ? [
      { id: 'documents', label: '📁 Documents', href: 'documents.html' },
      { id: 'countries', label: '🌍 Pays & Frais', href: 'countries.html' },
      { id: 'apikeys', label: '🔑 Clés API', href: 'apikeys.html' },
    ] : []),
  ];

  return `
    <header class="header">
      <div class="header-inner">
        <div class="header-logo">🏛</div>
        <div class="header-title">
          <h1>Administration</h1>
          <p>${user ? user.username : ''} · ${user && user.role === 'admin' ? 'Administrateur' : 'Personnel'}</p>
        </div>
        <nav class="header-nav">
          <a href="../../index.html">Site public</a>
          <a href="#" onclick="logout(); return false;">Déconnexion</a>
        </nav>
      </div>
    </header>
    <div class="admin-layout">
      <aside class="admin-sidebar">
        <nav>
          ${navItems.map(item => `
            <a href="${item.href}" class="${item.id === activePage ? 'active' : ''}">
              ${item.label}
            </a>
          `).join('')}
        </nav>
      </aside>
      <div class="admin-content" id="admin-content">
  `;
}

function renderAdminFooter() {
  return `</div></div>`;
}

function statusBadge(status) {
  const map = {
    pending: 'badge-pending',
    approved: 'badge-approved',
    rejected: 'badge-rejected',
    payment_verified: 'badge-payment',
    physical_docs_verified: 'badge-physical',
    finalized: 'badge-finalized',
  };
  const labels = {
    pending: '⏳ En attente',
    approved: '✅ Approuvé',
    rejected: '❌ Rejeté',
    payment_verified: '💰 Paiement vérifié',
    physical_docs_verified: '📁 Docs vérifiés',
    finalized: '🎉 Finalisé',
  };
  return `<span class="badge ${map[status] || 'badge-pending'}">${labels[status] || status}</span>`;
}

function showToast(msg, type = 'success') {
  const toast = document.createElement('div');
  toast.className = `alert alert-${type}`;
  toast.style.cssText = 'position:fixed;bottom:20px;right:20px;z-index:9999;max-width:360px;box-shadow:0 4px 12px rgba(0,0,0,0.2);animation:slideIn 0.3s ease';
  toast.textContent = msg;
  document.body.appendChild(toast);
  setTimeout(() => toast.remove(), 4000);
}

window.adminLayout = { requireAuth, logout, renderAdminHeader, renderAdminFooter, statusBadge, showToast, getUser };
