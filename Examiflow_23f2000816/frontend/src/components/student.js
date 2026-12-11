const StudentDashboard = {
  components: { StatusBadge },
  setup() {
    const d = ref(null),
      exps = ref([]);
    let timer = null;
    const loadExports = async () => {
      exps.value = await load(() => GET('/student/exports'), []);
      if (exps.value.some((x) => x.status === 'Pending')) {
        clearTimeout(timer);
        timer = setTimeout(loadExports, 2500);
      }
    };
    onMounted(async () => {
      d.value = await load(() => GET('/student/dashboard'), null);
      loadExports();
    });
    onBeforeUnmount(() => clearTimeout(timer));
    const exportCsv = async () => {
      if (await act(() => POST('/student/exports'))) loadExports();
    };
    return { d, exps, exportCsv, fmtDate, download };
  },
  template: `
    <div v-if="d">
      <page-header :title="'Welcome, ' + store.user.name" subtitle="Your examinations at a glance">
        <button class="btn btn-outline-primary" @click="exportCsv">
          Export history (CSV)
        </button></page-header
      >
      <div v-if="exps.length" class="alert alert-light border py-2 small">
        <b>History export:</b>
        <span v-for="x in exps.slice(0, 2)" :key="x.id" class="ms-2"
          ><status-badge :s="x.status" />
          <a
            v-if="x.status === 'Done'"
            class="cursor ms-1"
            @click="download('/student/exports/' + x.id + '/download', x.filename)"
            >download CSV</a
          ></span
        >
      </div>
      <div class="row g-3 mb-4">
        <div class="col-6 col-md-3">
          <stat-card
            label="Available examinations"
            :value="d.available_exams.length"
            icon="📝"
            tone="blue"
          />
        </div>
        <div class="col-6 col-md-3">
          <stat-card label="Open slots" :value="d.available_slots" icon="🗓️" tone="teal" />
        </div>
        <div class="col-6 col-md-3">
          <stat-card label="Upcoming" :value="d.upcoming.length" icon="⏰" tone="orange" />
        </div>
        <div class="col-6 col-md-3">
          <stat-card label="Published results" :value="d.results.length" icon="🎓" tone="green" />
        </div>
      </div>
      <div class="row g-3">
        <div class="col-lg-6">
          <div class="card h-100">
            <div class="card-body">
              <h6>Available examinations</h6>
              <div
                v-for="e in d.available_exams"
                :key="e.id"
                class="d-flex justify-content-between align-items-center border-bottom py-2"
              >
                <div>
                  {{ e.name }}
                  <div class="small text-muted">{{ e.course_code }} · {{ e.exam_type }}</div>
                </div>
                <router-link class="btn btn-sm btn-primary" :to="'/student/exams/' + e.id"
                  >Book slot</router-link
                >
              </div>
              <div v-if="!d.available_exams.length" class="text-muted small">
                Nothing open for booking right now.
              </div>
            </div>
          </div>
        </div>
        <div class="col-lg-6">
          <div class="card h-100">
            <div class="card-body">
              <h6>Upcoming examinations</h6>
              <div v-for="b in d.upcoming" :key="b.id" class="border-bottom py-2">
                <b>{{ b.exam_name }}</b>
                <div class="small">
                  {{ fmtDate(b.date) }} · {{ b.start_time }}–{{ b.end_time }} · {{ b.examiner_name }}
                </div>
                <a v-if="b.meeting_link" :href="b.meeting_link" target="_blank" class="small"
                  >Join link</a
                >
              </div>
              <div v-if="!d.upcoming.length" class="text-muted small">No upcoming examinations.</div>
            </div>
          </div>
        </div>
        <div class="col-12">
          <div class="card">
            <div class="card-body">
              <h6>Booked examination slots</h6>
              <div class="table-responsive">
                <table class="table table-sm align-middle mb-0">
                  <thead>
                    <tr>
                      <th>Examination</th>
                      <th>Date</th>
                      <th>Time</th>
                      <th>Examiner</th>
                      <th>Status</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="b in d.booked" :key="b.id">
                      <td>
                        {{ b.exam_name }}
                        <div class="small text-muted">{{ b.course_code }}</div>
                      </td>
                      <td>{{ fmtDate(b.date) }}</td>
                      <td>{{ b.start_time }}–{{ b.end_time }}</td>
                      <td>{{ b.examiner_name }}</td>
                      <td><status-badge :s="b.status" /></td>
                    </tr>
                    <tr v-if="!d.booked.length">
                      <td colspan="5" class="text-muted text-center">No booked slots yet</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
        <div class="col-12">
          <div class="card">
            <div class="card-body">
              <h6>Published results</h6>
              <div
                v-for="r in d.results"
                :key="r.evaluation.id"
                class="d-flex justify-content-between border-bottom py-2"
              >
                <span>{{ r.exam_name }}</span
                ><b>{{ r.evaluation.total_marks }} / {{ r.max_marks }}</b>
              </div>
              <div v-if="!d.results.length" class="text-muted small">No results published yet.</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,
  data() {
    return { store };
  },
};

const StudentExams = {
  components: { StatusBadge },
  setup() {
    const rows = ref([]),
      courses = ref([]),
      q = ref(''),
      type = ref(''),
      status = ref(''),
      course = ref('');
    const refresh = async () => {
      rows.value = await load(
        () =>
          GET(
            `/exams?q=${encodeURIComponent(q.value)}&type=${type.value}&status=${status.value}&course_id=${course.value}`
          ),
        []
      );
    };
    onMounted(async () => {
      courses.value = await load(() => GET('/courses'), []);
      refresh();
    });
    return { rows, courses, q, type, status, course, refresh, fmtDT };
  },
  template: `
    <div>
      <page-header title="Examinations" />
      <div class="row g-2 mb-3">
        <div class="col-md-4">
          <input class="form-control" placeholder="Search…" v-model="q" @input="refresh" />
        </div>
        <div class="col-md-3">
          <select class="form-select" v-model="course" @change="refresh">
            <option value="">All courses</option>
            <option v-for="c in courses" :value="c.id" :key="c.id">{{ c.code }}</option>
          </select>
        </div>
        <div class="col-md-2">
          <select class="form-select" v-model="type" @change="refresh">
            <option value="">Any type</option>
            <option>Viva</option>
            <option>Practical</option>
            <option>Project Demo</option>
            <option>Assessment</option>
          </select>
        </div>
        <div class="col-md-3">
          <select class="form-select" v-model="status" @change="refresh">
            <option value="">Any status</option>
            <option>Slot Creation</option>
            <option>Booking Open</option>
            <option>Closed</option>
            <option>Completed</option>
          </select>
        </div>
      </div>
      <div class="row g-3">
        <div class="col-md-6 col-xl-4" v-for="e in rows" :key="e.id">
          <div class="card h-100">
            <div class="card-body d-flex flex-column">
              <div class="d-flex justify-content-between">
                <h6>{{ e.name }}</h6>
                <status-badge :s="e.status" />
              </div>
              <div class="small text-muted mb-2">
                {{ e.course_code }} – {{ e.course_name }}<br />{{ e.exam_type }} ·
                {{ e.duration }} min · {{ e.max_marks }} marks
              </div>
              <div class="small mb-2">
                Booking: {{ fmtDT(e.book_start) }} → {{ fmtDT(e.book_end) }}
              </div>
              <div class="mt-auto">
                <span v-if="e.my_booking" class="badge text-bg-info me-2">You are booked</span>
                <router-link class="btn btn-sm btn-primary" :to="'/student/exams/' + e.id">{{
                  e.my_booking ? "View" : e.booking_window_open ? "View slots" : "Details"
                }}</router-link>
              </div>
            </div>
          </div>
        </div>
        <div v-if="!rows.length" class="text-muted">No examinations match.</div>
      </div>
    </div>
  `,
};

const StudentExamDetail = {
  components: { StatusBadge },
  props: ['id'],
  setup(props) {
    const e = ref(null),
      slots = ref([]),
      rubrics = ref([]);
    const refresh = async () => {
      e.value = await load(() => GET('/exams/' + props.id), null);
      slots.value = await load(() => GET('/exams/' + props.id + '/schedule'), []);
      rubrics.value = await load(() => GET('/exams/' + props.id + '/rubrics'), []);
    };
    onMounted(refresh);
    const book = async (s) => {
      if (
        confirm(
          'Book ' + fmtDate(s.date) + ' ' + s.start_time + ' with ' + s.examiner_name + '?'
        ) &&
        (await act(() => POST('/student/bookings', { slot_id: s.id })))
      )
        refresh();
    };
    return { e, slots, rubrics, book, fmtDT, fmtDate };
  },
  template: `
    <div v-if="e">
      <router-link to="/student/exams" class="small">← Examinations</router-link>
      <h4>{{ e.name }} <status-badge :s="e.status" /></h4>
      <div class="text-muted mb-3">
        {{ e.course_code }} – {{ e.course_name }} · {{ e.exam_type }} · {{ e.duration }} min ·
        {{ e.max_marks }} marks
      </div>
      <div class="alert alert-light border" v-if="e.instructions">
        <b>Instructions:</b> {{ e.instructions }}
      </div>
      <div class="alert py-2" :class="e.booking_window_open ? 'alert-success' : 'alert-secondary'">
        Booking {{ e.booking_window_open ? "is open" : "is not open" }} · {{ fmtDT(e.book_start) }} →
        {{ fmtDT(e.book_end) }}
      </div>
      <div class="card mb-3">
        <div class="card-body">
          <h6>Available slots</h6>
          <div class="table-responsive">
            <table class="table align-middle mb-0">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Time</th>
                  <th>Examiner</th>
                  <th>Seats left</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in slots" :key="s.id">
                  <td>{{ fmtDate(s.date) }}</td>
                  <td>{{ s.start_time }}–{{ s.end_time }}</td>
                  <td>{{ s.examiner_name }}</td>
                  <td>{{ s.available }}/{{ s.capacity }}</td>
                  <td class="text-end">
                    <button
                      class="btn btn-sm btn-primary"
                      :disabled="s.status !== 'Available' || !e.booking_window_open"
                      @click="book(s)"
                    >
                      {{ s.status === "Full" ? "Full" : "Book" }}
                    </button>
                  </td>
                </tr>
                <tr v-if="!slots.length">
                  <td colspan="5" class="text-muted text-center">No slots published yet</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
      <div class="card">
        <div class="card-body">
          <h6>Evaluation rubric</h6>
          <ul class="mb-0">
            <li v-for="r in rubrics" :key="r.id">
              {{ r.criterion }} – {{ r.max_marks }} marks (weight {{ r.weightage }})
            </li>
            <li v-if="!rubrics.length" class="text-muted list-unstyled">Not defined yet</li>
          </ul>
        </div>
      </div>
    </div>
  `,
};

const StudentBookings = {
  components: { StatusBadge },
  setup() {
    const rows = ref([]),
      exps = ref([]);
    let timer = null;
    const refresh = async () => {
      rows.value = await load(() => GET('/student/bookings'), []);
    };
    const loadExports = async () => {
      exps.value = await load(() => GET('/student/exports'), []);
      if (exps.value.some((x) => x.status === 'Pending')) {
        clearTimeout(timer);
        timer = setTimeout(loadExports, 2500);
      }
    };
    onMounted(() => {
      refresh();
      loadExports();
    });
    onBeforeUnmount(() => clearTimeout(timer));
    const cancel = async (b) => {
      if (confirm('Cancel this booking?') && (await act(() => DEL('/student/bookings/' + b.id))))
        refresh();
    };
    const exportCsv = async () => {
      if (await act(() => POST('/student/exports'))) loadExports();
    };
    return { rows, exps, cancel, exportCsv, fmtDate, fmtDT, download };
  },
  template: `
    <div>
      <div class="d-flex flex-wrap justify-content-between mb-3">
        <h4>My bookings &amp; history</h4>
        <button class="btn btn-outline-primary" @click="exportCsv">Export history (CSV)</button>
      </div>
      <div v-if="exps.length" class="alert alert-light border py-2 small">
        <b>Exports:</b>
        <span v-for="x in exps.slice(0, 3)" :key="x.id" class="ms-2"
          ><status-badge :s="x.status" />
          <a
            v-if="x.status === 'Done'"
            class="cursor"
            @click="download('/student/exports/' + x.id + '/download', x.filename)"
            >download</a
          ></span
        >
      </div>
      <div class="card">
        <div class="table-responsive">
          <table class="table align-middle mb-0">
            <thead>
              <tr>
                <th>Examination</th>
                <th>Date</th>
                <th>Time</th>
                <th>Examiner</th>
                <th>Status</th>
                <th>Evaluation</th>
                <th>Marks</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="b in rows" :key="b.id">
                <td>
                  {{ b.exam_name }}
                  <div class="small text-muted">{{ b.course_code }}</div>
                </td>
                <td>{{ fmtDate(b.date) }}</td>
                <td>{{ b.start_time }}–{{ b.end_time }}</td>
                <td>{{ b.examiner_name }}</td>
                <td><status-badge :s="b.status" /></td>
                <td><status-badge :s="b.evaluation_status" /></td>
                <td>{{ b.total_marks ?? "—" }}</td>
                <td class="text-end">
                  <button
                    v-if="b.can_cancel"
                    class="btn btn-sm btn-outline-danger"
                    @click="cancel(b)"
                  >
                    Cancel
                  </button>
                </td>
              </tr>
              <tr v-if="!rows.length">
                <td colspan="8" class="text-center text-muted py-4">No bookings yet</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `,
};

const StudentResults = {
  setup() {
    const rows = ref([]);
    onMounted(async () => {
      rows.value = await load(() => GET('/student/results'), []);
    });
    return { rows, fmtDate };
  },
  template: `
    <div>
      <page-header title="Published results" />
      <div v-if="!rows.length" class="text-muted">No results have been published yet.</div>
      <div class="card mb-3" v-for="r in rows" :key="r.evaluation.id">
        <div class="card-body">
          <div class="d-flex justify-content-between">
            <div>
              <h6 class="mb-0">{{ r.exam_name }}</h6>
              <div class="small text-muted">
                {{ r.course_code }} · {{ fmtDate(r.date) }} · Examiner: {{ r.examiner_name }}
              </div>
            </div>
            <div class="fs-4 fw-bold text-primary">
              {{ r.evaluation.total_marks
              }}<small class="text-muted fs-6"> / {{ r.max_marks }}</small>
            </div>
          </div>
          <table class="table table-sm mt-3 mb-2">
            <tbody>
              <tr v-for="s in r.evaluation.scores" :key="s.rubric_id">
                <td>{{ s.criterion }}</td>
                <td class="text-end">{{ s.marks }} / {{ s.max_marks }}</td>
              </tr>
            </tbody>
          </table>
          <div class="border-start border-3 ps-3">
            <div class="small text-muted">Examiner feedback</div>
            {{ r.evaluation.remarks }}
          </div>
          <button class="btn btn-sm btn-outline-secondary mt-3" onclick="window.print()">
            Print scorecard
          </button>
        </div>
      </div>
    </div>
  `,
};
