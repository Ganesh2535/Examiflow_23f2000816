const home = () =>
  ({ admin: '/admin', examiner: '/examiner', student: '/student' })[store.user?.role] || '/login';

const routes = [
  { path: '/', redirect: () => home() },
  { path: '/login', component: LoginView, meta: { public: true } },
  { path: '/register', component: RegisterView, meta: { public: true } },
  { path: '/profile', component: ProfileView },
  { path: '/admin', component: AdminDashboard, meta: { role: 'admin' } },
  { path: '/admin/courses', component: AdminCourses, meta: { role: 'admin' } },
  { path: '/admin/exams', component: AdminExams, meta: { role: 'admin' } },
  { path: '/admin/exams/:id', component: AdminExamDetail, props: true, meta: { role: 'admin' } },
  { path: '/admin/examiners', component: AdminExaminers, meta: { role: 'admin' } },
  { path: '/admin/students', component: AdminStudents, meta: { role: 'admin' } },
  { path: '/admin/slots', component: AdminSlots, meta: { role: 'admin' } },
  { path: '/admin/bookings', component: AdminBookings, meta: { role: 'admin' } },
  { path: '/admin/search', component: AdminSearch, meta: { role: 'admin' } },
  { path: '/admin/reports', component: AdminReports, meta: { role: 'admin' } },
  { path: '/examiner', component: ExaminerDashboard, meta: { role: 'examiner' } },
  { path: '/examiner/slots', component: ExaminerSlots, meta: { role: 'examiner' } },
  { path: '/examiner/bookings', component: ExaminerBookings, meta: { role: 'examiner' } },
  { path: '/student', component: StudentDashboard, meta: { role: 'student' } },
  { path: '/student/exams', component: StudentExams, meta: { role: 'student' } },
  {
    path: '/student/exams/:id',
    component: StudentExamDetail,
    props: true,
    meta: { role: 'student' },
  },
  { path: '/student/bookings', component: StudentBookings, meta: { role: 'student' } },
  { path: '/student/results', component: StudentResults, meta: { role: 'student' } },
  { path: '/:pathMatch(.*)*', redirect: '/' },
];

const router = VueRouter.createRouter({ history: VueRouter.createWebHashHistory(), routes });
router.beforeEach((to) => {
  if (to.meta.public) return store.user ? home() : true;
  if (!store.user) return '/login';
  if (to.meta.role && to.meta.role !== store.user.role) return home();
  return true;
});

const App = {
  components: { NavBar, ToastHost },
  template: `
    <div class="d-flex flex-column min-vh-100">
      <nav-bar />
      <main class="container py-4"><router-view :key="$route.fullPath" /></main>
      <footer class="site-footer">Examination Management Portal · MAD-2 project</footer>
      <toast-host />
    </div>
  `,
};

const app = Vue.createApp(App);
app
  .component('StatCard', StatCard)
  .component('PageHeader', PageHeader)
  .component('EmptyState', EmptyState);
app.use(router).mount('#app');
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/static/sw.js').catch(() => {});
