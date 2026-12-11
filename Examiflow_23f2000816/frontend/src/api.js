const { ref, reactive, computed, onMounted, onBeforeUnmount, watch, nextTick } = Vue;

const store = reactive({
  user: JSON.parse(localStorage.getItem('emp_user') || 'null'),
  toasts: [],
  unread: 0,
});

function setSession(token, user) {
  localStorage.setItem('emp_token', token);
  localStorage.setItem('emp_user', JSON.stringify(user));
  store.user = user;
}
function clearSession() {
  localStorage.removeItem('emp_token');
  localStorage.removeItem('emp_user');
  store.user = null;
}
function toast(message, type = 'success') {
  const t = { id: Date.now() + Math.random(), message, type };
  store.toasts.push(t);
  setTimeout(() => {
    store.toasts = store.toasts.filter((x) => x.id !== t.id);
  }, 4500);
}

async function api(method, url, body) {
  const opts = { method, headers: { 'Content-Type': 'application/json' } };
  const tk = localStorage.getItem('emp_token');
  if (tk) opts.headers.Authorization = 'Bearer ' + tk;
  if (body !== undefined) opts.body = JSON.stringify(body);
  const res = await fetch('/api' + url, opts);
  let json = {};
  try {
    json = await res.json();
  } catch (e) {
    /* non-json */
  }
  if (res.status === 401 && !url.startsWith('/auth/login')) {
    clearSession();
    router.push('/login');
  }
  if (!res.ok) throw new Error(json.error || 'Request failed (' + res.status + ')');
  return json;
}
const GET = (u) => api('GET', u).then((r) => r.data);
const POST = (u, b) => api('POST', u, b || {});
const PUT = (u, b) => api('PUT', u, b || {});
const DEL = (u) => api('DELETE', u);

// run an action, toast the outcome, never throw
async function act(fn, okMsg) {
  try {
    const r = await fn();
    toast(okMsg || (r && r.message) || 'Done');
    return r || true;
  } catch (e) {
    toast(e.message, 'danger');
    return null;
  }
}
async function load(fn, fallback) {
  try {
    return await fn();
  } catch (e) {
    toast(e.message, 'danger');
    return fallback;
  }
}
async function fetchBlob(url) {
  const res = await fetch('/api' + url, {
    headers: { Authorization: 'Bearer ' + localStorage.getItem('emp_token') },
  });
  if (!res.ok) throw new Error('Download failed');
  return res.blob();
}
async function download(url, filename) {
  try {
    const a = document.createElement('a');
    a.href = URL.createObjectURL(await fetchBlob(url));
    a.download = filename;
    a.click();
  } catch (e) {
    toast(e.message, 'danger');
  }
}
async function openHtml(url) {
  try {
    const b = await fetchBlob(url);
    window.open(URL.createObjectURL(new Blob([await b.text()], { type: 'text/html' })));
  } catch (e) {
    toast(e.message, 'danger');
  }
}

const fmtDT = (s) =>
  s ? new Date(s).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' }) : '—';
const fmtDate = (s) =>
  s
    ? new Date(s + (s.length === 10 ? 'T00:00' : '')).toLocaleDateString([], {
        dateStyle: 'medium',
      })
    : '—';
const dtLocal = (s) => (s ? s.slice(0, 16) : '');
const nz = (v) => (v === '' || v === undefined ? null : v);
const BADGE = {
  Draft: 'secondary',
  'Slot Creation': 'info',
  'Booking Open': 'success',
  Closed: 'warning',
  Completed: 'primary',
  Available: 'success',
  Full: 'danger',
  Cancelled: 'secondary',
  Booked: 'info',
  Active: 'success',
  Inactive: 'secondary',
  Submitted: 'success',
  Pending: 'warning',
  Done: 'success',
  Failed: 'danger',
};
