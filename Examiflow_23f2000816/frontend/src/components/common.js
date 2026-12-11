const StatCard = {
  props: ['label', 'value', 'icon', 'tone'],
  template: `
    <div class="stat-card" :class="'tone-' + (tone || 'blue')">
      <div class="stat-icon">{{ icon }}</div>
      <div>
        <div class="num">{{ value ?? "–" }}</div>
        <div class="lbl">{{ label }}</div>
      </div>
    </div>
  `,
};

const PageHeader = {
  props: ['title', 'subtitle'],
  template: `
    <div class="page-header">
      <div>
        <h4>{{ title }}</h4>
        <div class="sub" v-if="subtitle">{{ subtitle }}</div>
      </div>
      <div class="d-flex flex-wrap gap-2"><slot /></div>
    </div>
  `,
};

const EmptyState = {
  props: ['icon', 'text'],
  template: `
    <div class="empty-state">
      <div class="ico">{{ icon || "📭" }}</div>
      <div>{{ text }}</div>
    </div>
  `,
};

const StatusBadge = {
  props: ['s'],
  template: `
    <span class="badge" :class="'text-bg-' + (BADGE[s] || 'secondary')">{{ s }}</span>
  `,
  setup() {
    return { BADGE };
  },
};

const AppModal = {
  props: ['title', 'size'],
  emits: ['close'],
  template: `
    <div class="modal-backdrop-custom" @mousedown.self="$emit('close')">
      <div class="modal-dialog mx-auto" :class="size || ''" style="margin-top: 3vh">
        <div class="modal-content">
          <div class="modal-header">
            <h5 class="modal-title">{{ title }}</h5>
            <button type="button" class="btn-close" @click="$emit('close')"></button>
          </div>
          <div class="modal-body"><slot /></div>
        </div>
      </div>
    </div>
  `,
};

const ToastHost = {
  setup() {
    return { store };
  },
  template: `
    <div class="toast-host">
      <div
        v-for="t in store.toasts"
        :key="t.id"
        class="alert shadow-sm py-2 mb-2"
        :class="'alert-' + t.type"
      >
        {{ t.message }}
      </div>
    </div>
  `,
};

const ChartBox = {
  props: ['type', 'labels', 'values', 'title', 'color'],
  setup(props) {
    const el = ref(null);
    let chart = null;
    const draw = () => {
      if (!el.value) return;
      if (chart) chart.destroy();
      chart = new Chart(el.value, {
        type: props.type,
        data: {
          labels: props.labels,
          datasets: [
            {
              label: props.title,
              data: props.values,
              backgroundColor:
                props.type === 'line' ? 'rgba(13,110,253,.15)' : props.color || '#0d6efd',
              borderColor: props.color || '#0d6efd',
              fill: true,
              tension: 0.3,
              maxBarThickness: 56,
              borderRadius: 6,
            },
          ],
        },
        options: {
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
        },
      });
    };
    onMounted(draw);
    watch(() => [props.labels, props.values], draw);
    onBeforeUnmount(() => chart && chart.destroy());
    return { el };
  },
  template: `
    <div class="card h-100">
      <div class="card-body">
        <h6 class="text-muted">{{ title }}</h6>
        <div class="chart-box"><canvas ref="el"></canvas></div>
      </div>
    </div>
  `,
};

const LoginView = {
  setup() {
    const f = reactive({ email: '', password: '' });
    const busy = ref(false);
    const submit = async () => {
      busy.value = true;
      try {
        const r = await POST('/auth/login', f);
        setSession(r.data.token, r.data.user);
        router.push('/');
      } catch (e) {
        toast(e.message, 'danger');
      } finally {
        busy.value = false;
      }
    };
    return { f, busy, submit };
  },
  template: `
    <div class="auth-wrap">
      <div class="card auth-card">
        <div class="auth-hero">
          <h2>Examination Management Portal</h2>
          <p class="mb-0 opacity-75">
            One place to schedule, book, conduct and evaluate examinations.
          </p>
          <ul>
            <li><span>🗓️</span>Examiners publish slots, students book in a click</li>
            <li><span>📝</span>Rubric-based marking with written feedback</li>
            <li><span>📊</span>Live analytics and monthly reports for admins</li>
          </ul>
        </div>
        <div class="auth-form">
          <h4 class="mb-1">Welcome back</h4>
          <p class="text-muted small mb-4">Sign in as admin, examiner or student</p>
          <form @submit.prevent="submit">
            <div class="mb-3">
              <label class="form-label">Email</label>
              <input
                type="email"
                class="form-control"
                v-model="f.email"
                required
                autofocus
                placeholder="you@example.com"
              />
            </div>
            <div class="mb-3">
              <label class="form-label">Password</label>
              <input
                type="password"
                class="form-control"
                v-model="f.password"
                required
                placeholder="••••••••"
              />
            </div>
            <button class="btn btn-primary w-100 py-2" :disabled="busy">
              {{ busy ? "Signing in…" : "Login" }}
            </button>
          </form>
          <hr />
          <div class="text-center small">
            New student? <router-link to="/register">Create an account</router-link>
          </div>
        </div>
      </div>
    </div>
  `,
};

const RegisterView = {
  setup() {
    const f = reactive({ name: '', email: '', password: '', roll_no: '', phone: '' });
    const submit = async () => {
      try {
        const r = await POST('/auth/register', f);
        setSession(r.data.token, r.data.user);
        toast('Welcome!');
        router.push('/');
      } catch (e) {
        toast(e.message, 'danger');
      }
    };
    return { f, submit };
  },
  template: `
    <div class="auth-wrap">
      <div class="card auth-card">
        <div class="auth-hero">
          <h2>Join as a student</h2>
          <p class="mb-0 opacity-75">
            Browse examinations, book your slot and see your results and feedback.
          </p>
          <ul>
            <li><span>🔎</span>Search and filter all examinations</li>
            <li><span>✅</span>Book or cancel before the deadline</li>
            <li><span>🎓</span>View published results and remarks</li>
          </ul>
        </div>
        <div class="auth-form">
          <h4 class="mb-3">Student registration</h4>
          <form @submit.prevent="submit" class="row g-3">
            <div class="col-12">
              <label class="form-label">Full name</label
              ><input class="form-control" v-model="f.name" required maxlength="120" />
            </div>
            <div class="col-12">
              <label class="form-label">Email</label
              ><input type="email" class="form-control" v-model="f.email" required />
            </div>
            <div class="col-md-6">
              <label class="form-label">Roll / Student no.</label
              ><input class="form-control" v-model="f.roll_no" maxlength="50" />
            </div>
            <div class="col-md-6">
              <label class="form-label">Phone</label
              ><input
                class="form-control"
                v-model="f.phone"
                pattern="[0-9+\\- ]{7,20}"
                title="Digits, +, - and spaces (7-20 chars)"
              />
            </div>
            <div class="col-12">
              <label class="form-label">Password (min 6)</label
              ><input
                type="password"
                class="form-control"
                v-model="f.password"
                required
                minlength="6"
              />
            </div>
            <div class="col-12"><button class="btn btn-primary w-100">Register</button></div>
          </form>
          <div class="text-center small mt-3">
            Already registered? <router-link to="/login">Sign in</router-link>
          </div>
        </div>
      </div>
    </div>
  `,
};

const ProfileView = {
  setup() {
    const u = store.user;
    const f = reactive({
      name: u.name,
      phone: u.phone || '',
      roll_no: u.roll_no || '',
      department: u.department || '',
      current_password: '',
      new_password: '',
    });
    const save = async () => {
      const r = await act(() => PUT('/auth/me', f), 'Profile updated');
      if (r && r.data) {
        setSession(localStorage.getItem('emp_token'), r.data);
        f.current_password = f.new_password = '';
      }
    };
    return { f, save, role: u.role, email: u.email };
  },
  template: `
    <div class="row justify-content-center">
      <div class="col-md-7 col-lg-6">
        <div class="card">
          <div class="card-body p-4">
            <h4>
              My profile <span class="badge text-bg-secondary text-capitalize fs-6">{{ role }}</span>
            </h4>
            <form @submit.prevent="save" class="row g-3 mt-1">
              <div class="col-12">
                <label class="form-label">Email</label
                ><input class="form-control" :value="email" disabled />
              </div>
              <div class="col-12">
                <label class="form-label">Name</label
                ><input class="form-control" v-model="f.name" required />
              </div>
              <div class="col-md-6">
                <label class="form-label">Phone</label
                ><input class="form-control" v-model="f.phone" pattern="[0-9+\\- ]{7,20}" />
              </div>
              <div class="col-md-6" v-if="role === 'student'">
                <label class="form-label">Roll no.</label
                ><input class="form-control" v-model="f.roll_no" />
              </div>
              <div class="col-md-6" v-if="role === 'examiner'">
                <label class="form-label">Department</label
                ><input class="form-control" v-model="f.department" />
              </div>
              <hr class="mb-0" />
              <div class="col-12 small text-muted">Change password (optional)</div>
              <div class="col-md-6">
                <input
                  type="password"
                  class="form-control"
                  v-model="f.current_password"
                  placeholder="Current password"
                />
              </div>
              <div class="col-md-6">
                <input
                  type="password"
                  class="form-control"
                  v-model="f.new_password"
                  placeholder="New password"
                  minlength="6"
                />
              </div>
              <div class="col-12"><button class="btn btn-primary">Save changes</button></div>
            </form>
          </div>
        </div>
      </div>
    </div>
  `,
};

const NavBar = {
  components: {},
  setup() {
    const open = ref(false),
      bell = ref(false),
      items = ref([]);
    const links = computed(
      () =>
        ({
          admin: [
            ['/admin', 'Dashboard'],
            ['/admin/courses', 'Courses'],
            ['/admin/exams', 'Examinations'],
            ['/admin/examiners', 'Examiners'],
            ['/admin/students', 'Students'],
            ['/admin/slots', 'Slots'],
            ['/admin/bookings', 'Bookings'],
            ['/admin/search', 'Search'],
            ['/admin/reports', 'Reports'],
          ],
          examiner: [
            ['/examiner', 'Dashboard'],
            ['/examiner/slots', 'My slots'],
            ['/examiner/bookings', 'Evaluations'],
          ],
          student: [
            ['/student', 'Dashboard'],
            ['/student/exams', 'Examinations'],
            ['/student/bookings', 'My bookings'],
            ['/student/results', 'Results'],
          ],
        })[store.user && store.user.role] || []
    );
    const refresh = async () => {
      if (!store.user) return;
      try {
        const d = await GET('/notifications');
        items.value = d.items;
        store.unread = d.unread;
      } catch (e) {
        /* ignore */
      }
    };
    let timer;
    onMounted(() => {
      refresh();
      timer = setInterval(refresh, 30000);
    });
    onBeforeUnmount(() => clearInterval(timer));
    const toggleBell = async () => {
      bell.value = !bell.value;
      if (bell.value) {
        await refresh();
        if (store.unread) {
          await POST('/notifications/read');
          store.unread = 0;
        }
      }
    };
    const logout = () => {
      clearSession();
      router.push('/login');
    };
    return { open, bell, items, links, store, logout, toggleBell, fmtDT };
  },
  template: `
    <nav class="navbar navbar-expand-lg navbar-dark bg-primary sticky-top">
      <div class="container">
        <router-link class="navbar-brand brand" to="/"
          ><span class="brand-logo"
            ><svg viewBox="0 0 64 64">
              <path d="M18 8h22l10 10v38H18z" fill="#2563eb" />
              <path
                d="M25 30h18M25 38h18M25 46h11"
                stroke="#fff"
                stroke-width="4"
                stroke-linecap="round"
              /></svg></span
          >EMP</router-link
        >
        <button class="navbar-toggler" @click="open = !open">
          <span class="navbar-toggler-icon"></span>
        </button>
        <div class="navbar-collapse" :class="{ collapse: !open }">
          <ul class="navbar-nav me-auto" v-if="store.user">
            <li class="nav-item" v-for="l in links" :key="l[0]" @click="open = false">
              <router-link class="nav-link" :to="l[0]" exact-active-class="active">{{
                l[1]
              }}</router-link>
            </li>
          </ul>
          <ul class="navbar-nav ms-auto align-items-lg-center" v-if="store.user">
            <li class="nav-item position-relative me-lg-2">
              <a class="nav-link cursor" @click="toggleBell"
                >Alerts
                <span v-if="store.unread" class="badge text-bg-danger">{{ store.unread }}</span></a
              >
              <div
                v-if="bell"
                class="card position-absolute end-0 text-dark"
                style="width: 320px; max-width: 90vw; z-index: 1060"
              >
                <div class="list-group list-group-flush" style="max-height: 60vh; overflow: auto">
                  <div v-if="!items.length" class="list-group-item text-muted">No notifications</div>
                  <div v-for="n in items" :key="n.id" class="list-group-item small">
                    {{ n.message }}
                    <div class="text-muted">{{ fmtDT(n.created_at) }}</div>
                  </div>
                </div>
              </div>
            </li>
            <li class="nav-item" @click="open = false">
              <router-link class="nav-link" to="/profile">{{ store.user.name }}</router-link>
            </li>
            <li class="nav-item"><a class="nav-link cursor" @click="logout">Logout</a></li>
          </ul>
        </div>
      </div>
    </nav>
  `,
};
