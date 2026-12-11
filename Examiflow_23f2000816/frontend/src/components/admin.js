const AdminDashboard = {
  components: { ChartBox },
  setup() {
    const stats = ref({}),
      an = ref(null);
    onMounted(async () => {
      stats.value = await load(() => GET('/admin/stats'), {});
      an.value = await load(() => GET('/admin/analytics'), null);
    });
    const cards = [
      ['courses', 'Courses', '📚', 'blue'],
      ['exams', 'Examinations', '📝', 'purple'],
      ['students', 'Students', '🎓', 'green'],
      ['examiners', 'Examiners', '👨‍🏫', 'orange'],
      ['slots', 'Exam slots', '🗓️', 'teal'],
      ['bookings', 'Bookings', '📌', 'red'],
    ];
    return { stats, an, cards };
  },
  template: `
    <div>
      <page-header
        title="Admin dashboard"
        subtitle="Overview of courses, examinations and activity"
      />
      <div class="row g-3 mb-4">
        <div class="col-6 col-md-4 col-xxl-2" v-for="c in cards" :key="c[0]">
          <stat-card :label="c[1]" :value="stats[c[0]]" :icon="c[2]" :tone="c[3]" />
        </div>
      </div>
      <div class="row g-3" v-if="an">
        <div class="col-lg-4">
          <chart-box
            type="bar"
            title="Popular examinations (bookings)"
            :labels="an.popular.map((x) => x.label)"
            :values="an.popular.map((x) => x.value)"
          />
        </div>
        <div class="col-lg-4">
          <chart-box
            type="bar"
            color="#198754"
            title="Examiner workload (booked students)"
            :labels="an.workload.map((x) => x.label)"
            :values="an.workload.map((x) => x.value)"
          />
        </div>
        <div class="col-lg-4">
          <chart-box
            type="line"
            color="#fd7e14"
            title="Booking trend (last 14 days)"
            :labels="an.trend.map((x) => x.label.slice(5))"
            :values="an.trend.map((x) => x.value)"
          />
        </div>
      </div>
    </div>
  `,
};

const AdminCourses = {
  components: { AppModal, StatusBadge },
  setup() {
    const rows = ref([]),
      modal = ref(false),
      f = reactive({});
    const refresh = async () => {
      rows.value = await load(() => GET('/courses'), []);
    };
    onMounted(refresh);
    const edit = (c) => {
      Object.assign(
        f,
        { id: null, code: '', name: '', description: '', credits: 0, status: 'Active' },
        c || {}
      );
      modal.value = true;
    };
    const save = async () => {
      const r = await act(() =>
        f.id ? PUT('/admin/courses/' + f.id, f) : POST('/admin/courses', f)
      );
      if (r) {
        modal.value = false;
        refresh();
      }
    };
    const remove = async (c) => {
      if (
        confirm('Delete course ' + c.code + '?') &&
        (await act(() => DEL('/admin/courses/' + c.id)))
      )
        refresh();
    };
    return { rows, modal, f, edit, save, remove };
  },
  template: `
    <div>
      <div class="d-flex justify-content-between mb-3">
        <h4>Courses</h4>
        <button class="btn btn-primary" @click="edit()">+ New course</button>
      </div>
      <div class="card">
        <div class="table-responsive">
          <table class="table table-hover mb-0 align-middle">
            <thead>
              <tr>
                <th>Code</th>
                <th>Name</th>
                <th>Credits</th>
                <th>Exams</th>
                <th>Status</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="c in rows" :key="c.id">
                <td>{{ c.code }}</td>
                <td>
                  {{ c.name }}
                  <div class="small text-muted">{{ c.description }}</div>
                </td>
                <td>{{ c.credits }}</td>
                <td>{{ c.exam_count }}</td>
                <td><status-badge :s="c.status" /></td>
                <td class="text-end text-nowrap">
                  <button class="btn btn-sm btn-outline-primary me-1" @click="edit(c)">Edit</button>
                  <button class="btn btn-sm btn-outline-danger" @click="remove(c)">Delete</button>
                </td>
              </tr>
              <tr v-if="!rows.length">
                <td colspan="6" class="text-center text-muted py-4">No courses yet</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <app-modal v-if="modal" :title="f.id ? 'Edit course' : 'New course'" @close="modal = false">
        <form @submit.prevent="save" class="row g-3">
          <div class="col-md-4">
            <label class="form-label">Code</label
            ><input class="form-control" v-model="f.code" required maxlength="30" />
          </div>
          <div class="col-md-8">
            <label class="form-label">Name</label
            ><input class="form-control" v-model="f.name" required maxlength="150" />
          </div>
          <div class="col-12">
            <label class="form-label">Description</label
            ><textarea class="form-control" rows="2" v-model="f.description"></textarea>
          </div>
          <div class="col-md-6">
            <label class="form-label">Credits</label
            ><input type="number" min="0" max="50" class="form-control" v-model.number="f.credits" />
          </div>
          <div class="col-md-6">
            <label class="form-label">Status</label
            ><select class="form-select" v-model="f.status">
              <option>Active</option>
              <option>Inactive</option>
            </select>
          </div>
          <div class="col-12 text-end"><button class="btn btn-primary">Save</button></div>
        </form></app-modal
      >
    </div>
  `,
};

const AdminExams = {
  components: { AppModal, StatusBadge },
  setup() {
    const rows = ref([]),
      courses = ref([]),
      modal = ref(false),
      f = reactive({}),
      q = ref(''),
      status = ref('');
    const refresh = async () => {
      rows.value = await load(
        () => GET('/exams?q=' + encodeURIComponent(q.value) + '&status=' + status.value),
        []
      );
    };
    onMounted(async () => {
      courses.value = await load(() => GET('/courses'), []);
      refresh();
    });
    const edit = (e) => {
      Object.assign(
        f,
        {
          id: null,
          course_id: courses.value[0]?.id,
          name: '',
          exam_type: 'Viva',
          duration: 20,
          max_marks: 100,
          instructions: '',
          slot_start: '',
          slot_end: '',
          book_start: '',
          book_end: '',
        },
        e
          ? {
              ...e,
              slot_start: dtLocal(e.slot_start),
              slot_end: dtLocal(e.slot_end),
              book_start: dtLocal(e.book_start),
              book_end: dtLocal(e.book_end),
            }
          : {}
      );
      modal.value = true;
    };
    const save = async () => {
      const body = {
        ...f,
        slot_start: nz(f.slot_start),
        slot_end: nz(f.slot_end),
        book_start: nz(f.book_start),
        book_end: nz(f.book_end),
      };
      const r = await act(() =>
        f.id ? PUT('/admin/exams/' + f.id, body) : POST('/admin/exams', body)
      );
      if (r) {
        modal.value = false;
        refresh();
      }
    };
    const remove = async (e) => {
      if (confirm('Delete ' + e.name + '?') && (await act(() => DEL('/admin/exams/' + e.id))))
        refresh();
    };
    return { rows, courses, modal, f, q, status, refresh, edit, save, remove, fmtDT };
  },
  template: `
    <div>
      <div class="d-flex flex-wrap gap-2 justify-content-between mb-3">
        <h4>Examinations</h4>
        <button class="btn btn-primary" @click="edit()" :disabled="!courses.length">
          + New examination
        </button>
      </div>
      <div class="row g-2 mb-3">
        <div class="col-md-6">
          <input
            class="form-control"
            placeholder="Search by name, course..."
            v-model="q"
            @input="refresh"
          />
        </div>
        <div class="col-md-3">
          <select class="form-select" v-model="status" @change="refresh">
            <option value="">All statuses</option>
            <option>Draft</option>
            <option>Slot Creation</option>
            <option>Booking Open</option>
            <option>Closed</option>
            <option>Completed</option>
          </select>
        </div>
      </div>
      <div class="card">
        <div class="table-responsive">
          <table class="table table-hover mb-0 align-middle">
            <thead>
              <tr>
                <th>Examination</th>
                <th>Course</th>
                <th>Type</th>
                <th>Marks</th>
                <th>Examiners</th>
                <th>Slots</th>
                <th>Status</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="e in rows" :key="e.id">
                <td>
                  <router-link :to="'/admin/exams/' + e.id">{{ e.name }}</router-link>
                </td>
                <td>{{ e.course_code }}</td>
                <td>{{ e.exam_type }}</td>
                <td>{{ e.max_marks }}</td>
                <td>{{ e.examiners.map((x) => x.name).join(", ") || "—" }}</td>
                <td>{{ e.slot_count }}</td>
                <td><status-badge :s="e.status" /></td>
                <td class="text-end text-nowrap">
                  <router-link
                    class="btn btn-sm btn-outline-success me-1"
                    :to="'/admin/exams/' + e.id"
                    >Manage</router-link
                  >
                  <button class="btn btn-sm btn-outline-primary me-1" @click="edit(e)">Edit</button>
                  <button class="btn btn-sm btn-outline-danger" @click="remove(e)">Delete</button>
                </td>
              </tr>
              <tr v-if="!rows.length">
                <td colspan="8" class="text-center text-muted py-4">No examinations found</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <app-modal
        v-if="modal"
        :title="f.id ? 'Edit examination' : 'New examination'"
        size="modal-lg"
        @close="modal = false"
      >
        <form @submit.prevent="save" class="row g-3">
          <div class="col-md-6">
            <label class="form-label">Course</label
            ><select class="form-select" v-model="f.course_id" required>
              <option v-for="c in courses" :value="c.id" :key="c.id">
                {{ c.code }} – {{ c.name }}
              </option>
            </select>
          </div>
          <div class="col-md-6">
            <label class="form-label">Examination name</label
            ><input class="form-control" v-model="f.name" required maxlength="150" />
          </div>
          <div class="col-md-4">
            <label class="form-label">Type</label
            ><select class="form-select" v-model="f.exam_type">
              <option>Viva</option>
              <option>Practical</option>
              <option>Project Demo</option>
              <option>Assessment</option>
            </select>
          </div>
          <div class="col-md-4">
            <label class="form-label">Duration (min)</label
            ><input
              type="number"
              min="1"
              max="1440"
              class="form-control"
              v-model.number="f.duration"
              required
            />
          </div>
          <div class="col-md-4">
            <label class="form-label">Maximum marks</label
            ><input
              type="number"
              min="1"
              step="any"
              class="form-control"
              v-model.number="f.max_marks"
              required
            />
          </div>
          <div class="col-md-6">
            <label class="form-label">Slot creation starts</label
            ><input type="datetime-local" class="form-control" v-model="f.slot_start" />
          </div>
          <div class="col-md-6">
            <label class="form-label">Slot creation ends</label
            ><input type="datetime-local" class="form-control" v-model="f.slot_end" />
          </div>
          <div class="col-md-6">
            <label class="form-label">Booking starts</label
            ><input type="datetime-local" class="form-control" v-model="f.book_start" />
          </div>
          <div class="col-md-6">
            <label class="form-label">Booking ends (cancellation deadline)</label
            ><input type="datetime-local" class="form-control" v-model="f.book_end" />
          </div>
          <div class="col-12">
            <label class="form-label">Instructions (shown in reminders)</label
            ><textarea class="form-control" rows="2" v-model="f.instructions"></textarea>
          </div>
          <div class="col-12 text-end"><button class="btn btn-primary">Save</button></div>
        </form></app-modal
      >
    </div>
  `,
};

const AdminExamDetail = {
  components: { AppModal, StatusBadge },
  props: ['id'],
  setup(props) {
    const e = ref(null),
      rubrics = ref([]),
      slots = ref([]),
      bookings = ref([]),
      examiners = ref([]);
    const sel = ref([]),
      rm = ref(false),
      rf = reactive({}),
      sm = ref(false),
      sf = reactive({}),
      xm = ref(null);
    const refresh = async () => {
      e.value = await load(() => GET('/exams/' + props.id), null);
      if (!e.value) return;
      sel.value = e.value.examiners.map((x) => x.id);
      rubrics.value = await load(() => GET('/exams/' + props.id + '/rubrics'), []);
      slots.value = await load(() => GET('/admin/slots?exam_id=' + props.id), []);
      bookings.value = await load(() => GET('/admin/bookings?exam_id=' + props.id), []);
    };
    onMounted(async () => {
      examiners.value = (await load(() => GET('/admin/examiners'), [])).filter((x) => x.active);
      refresh();
    });
    const control = async (a) => {
      if (await act(() => POST('/admin/exams/' + props.id + '/control', { action: a }))) refresh();
    };
    const saveExaminers = async () => {
      if (
        await act(() => PUT('/admin/exams/' + props.id + '/examiners', { examiner_ids: sel.value }))
      )
        refresh();
    };
    const publish = async () => {
      if (
        confirm('Publish results to students?') &&
        (await act(() => POST('/admin/exams/' + props.id + '/publish')))
      )
        refresh();
    };
    const editRubric = (r) => {
      Object.assign(
        rf,
        { id: null, criterion: '', max_marks: 10, weightage: 1, description: '' },
        r || {}
      );
      rm.value = true;
    };
    const saveRubric = async () => {
      const r = await act(() =>
        rf.id
          ? PUT('/admin/rubrics/' + rf.id, rf)
          : POST('/admin/exams/' + props.id + '/rubrics', rf)
      );
      if (r) {
        rm.value = false;
        refresh();
      }
    };
    const delRubric = async (r) => {
      if (confirm('Remove criterion?') && (await act(() => DEL('/admin/rubrics/' + r.id))))
        refresh();
    };
    const editSlot = (s) => {
      Object.assign(sf, {
        id: s.id,
        date: s.date,
        start_time: s.start_time,
        end_time: s.end_time,
        capacity: s.capacity,
        meeting_link: s.meeting_link || '',
        examiner_id: s.examiner_id,
      });
      sm.value = true;
    };
    const saveSlot = async () => {
      const r = await act(() =>
        PUT('/admin/slots/' + sf.id, { ...sf, meeting_link: nz(sf.meeting_link) })
      );
      if (r) ((sm.value = false), refresh());
    };
    const changeExaminer = async () => {
      if (
        await act(() => PUT('/admin/slots/' + sf.id + '/examiner', { examiner_id: sf.examiner_id }))
      )
        ((sm.value = false), refresh());
    };
    const openMove = (b) => {
      xm.value = { b, slot_id: null };
    };
    const move = async () => {
      if (
        await act(() =>
          PUT('/admin/bookings/' + xm.value.b.id + '/reschedule', { slot_id: xm.value.slot_id })
        )
      )
        ((xm.value = null), refresh());
    };
    const totalWeight = computed(() => rubrics.value.reduce((a, r) => a + r.weightage, 0));
    return {
      e,
      rubrics,
      slots,
      bookings,
      examiners,
      sel,
      rm,
      rf,
      sm,
      sf,
      xm,
      control,
      saveExaminers,
      publish,
      editRubric,
      saveRubric,
      delRubric,
      editSlot,
      saveSlot,
      changeExaminer,
      openMove,
      move,
      totalWeight,
      fmtDT,
      fmtDate,
    };
  },
  template: `
    <div v-if="e">
      <div class="d-flex flex-wrap justify-content-between align-items-start mb-3">
        <div>
          <router-link to="/admin/exams" class="small">← Examinations</router-link>
          <h4 class="mb-0">{{ e.name }} <status-badge :s="e.status" /></h4>
          <div class="text-muted">
            {{ e.course_code }} · {{ e.exam_type }} · {{ e.duration }} min · {{ e.max_marks }} marks
          </div>
        </div>
        <div class="d-flex flex-wrap gap-2 mt-2">
          <button
            class="btn btn-outline-info btn-sm"
            v-if="!e.slot_creation_open"
            @click="control('open_slots')"
            :disabled="e.status === 'Completed'"
          >
            Open slot creation
          </button>
          <button class="btn btn-info btn-sm" v-else @click="control('close_slots')">
            Close slot creation
          </button>
          <button
            class="btn btn-outline-success btn-sm"
            v-if="!e.booking_open"
            @click="control('open_booking')"
            :disabled="e.status === 'Completed'"
          >
            Open booking
          </button>
          <button class="btn btn-success btn-sm" v-else @click="control('close_booking')">
            Close booking
          </button>
          <button class="btn btn-warning btn-sm" @click="publish">
            {{ e.results_published ? "Re-publish results" : "Publish results" }}
          </button>
        </div>
      </div>
      <div class="row g-3 mb-3">
        <div class="col-lg-6">
          <div class="card h-100">
            <div class="card-body">
              <h6>Timeline</h6>
              <table class="table table-sm mb-0">
                <tr>
                  <td>Slot creation</td>
                  <td>{{ fmtDT(e.slot_start) }} → {{ fmtDT(e.slot_end) }}</td>
                </tr>
                <tr>
                  <td>Slot booking</td>
                  <td>{{ fmtDT(e.book_start) }} → {{ fmtDT(e.book_end) }}</td>
                </tr>
                <tr>
                  <td>Slot creation now</td>
                  <td>{{ e.slot_window_open ? "Open" : "Closed" }}</td>
                </tr>
                <tr>
                  <td>Booking now</td>
                  <td>{{ e.booking_window_open ? "Open" : "Closed" }}</td>
                </tr>
                <tr>
                  <td>Results</td>
                  <td>{{ e.results_published ? "Published" : "Not published" }}</td>
                </tr>
              </table>
              <div class="small text-muted mt-2">Edit dates from the Examinations list.</div>
            </div>
          </div>
        </div>
        <div class="col-lg-6">
          <div class="card h-100">
            <div class="card-body">
              <h6>Assigned examiners</h6>
              <div class="form-check" v-for="x in examiners" :key="x.id">
                <input
                  class="form-check-input"
                  type="checkbox"
                  :id="'x' + x.id"
                  :value="x.id"
                  v-model="sel"
                />
                <label class="form-check-label" :for="'x' + x.id"
                  >{{ x.name }} <span class="text-muted small">{{ x.department }}</span></label
                >
              </div>
              <div v-if="!examiners.length" class="text-muted small">Add examiners first.</div>
              <button class="btn btn-sm btn-primary mt-2" @click="saveExaminers">
                Save assignment
              </button>
            </div>
          </div>
        </div>
      </div>

      <div class="card mb-3">
        <div class="card-body">
          <div class="d-flex justify-content-between mb-2">
            <h6 class="mb-0">
              Evaluation rubric
              <span class="text-muted small">(total weightage {{ totalWeight }})</span>
            </h6>
            <button class="btn btn-sm btn-primary" @click="editRubric()">+ Criterion</button>
          </div>
          <div class="table-responsive">
            <table class="table table-sm align-middle mb-0">
              <thead>
                <tr>
                  <th>Criterion</th>
                  <th>Max marks</th>
                  <th>Weightage</th>
                  <th>Description</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="r in rubrics" :key="r.id">
                  <td>{{ r.criterion }}</td>
                  <td>{{ r.max_marks }}</td>
                  <td>{{ r.weightage }}</td>
                  <td class="small">{{ r.description }}</td>
                  <td class="text-end text-nowrap">
                    <button class="btn btn-sm btn-outline-primary me-1" @click="editRubric(r)">
                      Edit</button
                    ><button class="btn btn-sm btn-outline-danger" @click="delRubric(r)">×</button>
                  </td>
                </tr>
                <tr v-if="!rubrics.length">
                  <td colspan="5" class="text-muted text-center">No criteria yet</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card mb-3">
        <div class="card-body">
          <h6>Examiner slots</h6>
          <div class="table-responsive">
            <table class="table table-sm align-middle mb-0">
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Time</th>
                  <th>Examiner</th>
                  <th>Seats</th>
                  <th>Status</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in slots" :key="s.id">
                  <td>{{ fmtDate(s.date) }}</td>
                  <td>{{ s.start_time }}–{{ s.end_time }}</td>
                  <td>{{ s.examiner_name }}</td>
                  <td>{{ s.booked }}/{{ s.capacity }}</td>
                  <td><status-badge :s="s.status" /></td>
                  <td class="text-end">
                    <button
                      class="btn btn-sm btn-outline-primary"
                      @click="editSlot(s)"
                      :disabled="['Completed', 'Cancelled'].includes(s.status)"
                    >
                      Reschedule / reassign
                    </button>
                  </td>
                </tr>
                <tr v-if="!slots.length">
                  <td colspan="6" class="text-muted text-center">No slots created yet</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <div class="card">
        <div class="card-body">
          <h6>Bookings</h6>
          <div class="table-responsive">
            <table class="table table-sm align-middle mb-0">
              <thead>
                <tr>
                  <th>Student</th>
                  <th>Date</th>
                  <th>Time</th>
                  <th>Examiner</th>
                  <th>Status</th>
                  <th>Marks</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="b in bookings" :key="b.id">
                  <td>
                    {{ b.student_name }}
                    <div class="small text-muted">{{ b.roll_no }}</div>
                  </td>
                  <td>{{ fmtDate(b.date) }}</td>
                  <td>{{ b.start_time }}</td>
                  <td>{{ b.examiner_name }}</td>
                  <td>
                    <status-badge :s="b.status" />
                    <span v-if="b.rescheduled" class="badge text-bg-light ms-1">moved</span>
                  </td>
                  <td>{{ b.total_marks ?? "—" }}</td>
                  <td class="text-end">
                    <button
                      v-if="b.status === 'Booked'"
                      class="btn btn-sm btn-outline-primary"
                      @click="openMove(b)"
                    >
                      Move
                    </button>
                  </td>
                </tr>
                <tr v-if="!bookings.length">
                  <td colspan="7" class="text-muted text-center">No bookings</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <app-modal v-if="rm" :title="rf.id ? 'Edit criterion' : 'New criterion'" @close="rm = false"
        ><form @submit.prevent="saveRubric" class="row g-3">
          <div class="col-12">
            <label class="form-label">Criterion</label
            ><input class="form-control" v-model="rf.criterion" required />
          </div>
          <div class="col-6">
            <label class="form-label">Max marks</label
            ><input
              type="number"
              min="0.1"
              step="any"
              class="form-control"
              v-model.number="rf.max_marks"
              required
            />
          </div>
          <div class="col-6">
            <label class="form-label">Weightage</label
            ><input
              type="number"
              min="0"
              step="any"
              class="form-control"
              v-model.number="rf.weightage"
              required
            />
          </div>
          <div class="col-12">
            <label class="form-label">Description</label
            ><textarea class="form-control" rows="2" v-model="rf.description"></textarea>
          </div>
          <div class="col-12 text-end"><button class="btn btn-primary">Save</button></div>
        </form></app-modal
      >

      <app-modal v-if="sm" title="Reschedule slot / change examiner" @close="sm = false"
        ><div class="row g-3">
          <div class="col-md-6">
            <label class="form-label">Date</label
            ><input type="date" class="form-control" v-model="sf.date" required />
          </div>
          <div class="col-md-3">
            <label class="form-label">Start</label
            ><input type="time" class="form-control" v-model="sf.start_time" required />
          </div>
          <div class="col-md-3">
            <label class="form-label">End</label
            ><input type="time" class="form-control" v-model="sf.end_time" required />
          </div>
          <div class="col-md-4">
            <label class="form-label">Capacity</label
            ><input type="number" min="1" class="form-control" v-model.number="sf.capacity" />
          </div>
          <div class="col-md-8">
            <label class="form-label">Meeting link</label
            ><input type="url" class="form-control" v-model="sf.meeting_link" />
          </div>
          <div class="col-12 text-end">
            <button class="btn btn-primary" @click="saveSlot">Save schedule</button>
          </div>
          <hr class="my-1" />
          <div class="col-md-8">
            <label class="form-label">Assigned examiner</label
            ><select class="form-select" v-model="sf.examiner_id">
              <option v-for="x in examiners" :value="x.id" :key="x.id">{{ x.name }}</option>
            </select>
          </div>
          <div class="col-md-4 d-flex align-items-end">
            <button class="btn btn-outline-primary w-100" @click="changeExaminer">
              Change examiner
            </button>
          </div>
        </div></app-modal
      >

      <app-modal v-if="xm" :title="'Move ' + xm.b.student_name" @close="xm = null">
        <label class="form-label">Target slot (any examiner)</label>
        <select class="form-select mb-3" v-model="xm.slot_id">
          <option :value="null" disabled>Select…</option>
          <option
            v-for="s in slots.filter((s) => s.status === 'Available' && s.id !== xm.b.slot_id)"
            :value="s.id"
            :key="s.id"
          >
            {{ fmtDate(s.date) }} {{ s.start_time }} · {{ s.examiner_name }} ({{ s.available }} left)
          </option>
        </select>
        <div class="text-end">
          <button class="btn btn-primary" :disabled="!xm.slot_id" @click="move">Move student</button>
        </div></app-modal
      >
    </div>
  `,
};

const AdminPeople = {
  props: ['role'],
  components: { AppModal, StatusBadge },
  setup(props) {
    const rows = ref([]),
      q = ref(''),
      modal = ref(false),
      f = reactive({});
    const refresh = async () => {
      rows.value = await load(
        () => GET('/admin/' + props.role + 's?q=' + encodeURIComponent(q.value)),
        []
      );
    };
    onMounted(refresh);
    const toggle = async (u) => {
      if (
        await act(
          () => PUT('/admin/users/' + u.id, { active: !u.active }),
          u.active ? 'Deactivated' : 'Activated'
        )
      )
        refresh();
    };
    const add = () => {
      Object.assign(f, { name: '', email: '', password: '', department: '', phone: '' });
      modal.value = true;
    };
    const save = async () => {
      if (await act(() => POST('/admin/examiners', f))) {
        modal.value = false;
        refresh();
      }
    };
    return { rows, q, refresh, toggle, add, save, modal, f };
  },
  template: `
    <div>
      <div class="d-flex justify-content-between mb-3">
        <h4 class="text-capitalize">{{ role }}s</h4>
        <button v-if="role === 'examiner'" class="btn btn-primary" @click="add">
          + Add examiner
        </button>
      </div>
      <input
        class="form-control mb-3"
        placeholder="Search name, email, department, roll no..."
        v-model="q"
        @input="refresh"
      />
      <div class="card">
        <div class="table-responsive">
          <table class="table table-hover mb-0 align-middle">
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>{{ role === "student" ? "Roll no." : "Department" }}</th>
                <th>Phone</th>
                <th>Status</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="u in rows" :key="u.id">
                <td>{{ u.name }}</td>
                <td>{{ u.email }}</td>
                <td>{{ role === "student" ? u.roll_no : u.department }}</td>
                <td>{{ u.phone }}</td>
                <td><status-badge :s="u.status" /></td>
                <td class="text-end">
                  <button
                    class="btn btn-sm"
                    :class="u.active ? 'btn-outline-danger' : 'btn-outline-success'"
                    @click="toggle(u)"
                  >
                    {{ u.active ? "Deactivate" : "Activate" }}
                  </button>
                </td>
              </tr>
              <tr v-if="!rows.length">
                <td colspan="6" class="text-center text-muted py-4">Nothing found</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <app-modal v-if="modal" title="Add examiner" @close="modal = false"
        ><form @submit.prevent="save" class="row g-3">
          <div class="col-12">
            <label class="form-label">Name</label
            ><input class="form-control" v-model="f.name" required />
          </div>
          <div class="col-12">
            <label class="form-label">Email</label
            ><input type="email" class="form-control" v-model="f.email" required />
          </div>
          <div class="col-md-6">
            <label class="form-label">Department</label
            ><input class="form-control" v-model="f.department" />
          </div>
          <div class="col-md-6">
            <label class="form-label">Phone</label
            ><input class="form-control" v-model="f.phone" pattern="[0-9+\\- ]{7,20}" />
          </div>
          <div class="col-12">
            <label class="form-label">Temporary password</label
            ><input class="form-control" v-model="f.password" required minlength="6" />
          </div>
          <div class="col-12 text-end"><button class="btn btn-primary">Create</button></div>
        </form></app-modal
      >
    </div>
  `,
};
const AdminExaminers = {
  components: { AdminPeople },
  template: `
    <admin-people role="examiner" :key="'e'" />
  `,
};
const AdminStudents = {
  components: { AdminPeople },
  template: `
    <admin-people role="student" :key="'s'" />
  `,
};

const AdminSlots = {
  components: { StatusBadge },
  setup() {
    const rows = ref([]),
      exams = ref([]),
      exam = ref('');
    const refresh = async () => {
      rows.value = await load(
        () => GET('/admin/slots' + (exam.value ? '?exam_id=' + exam.value : '')),
        []
      );
    };
    onMounted(async () => {
      exams.value = await load(() => GET('/exams'), []);
      refresh();
    });
    return { rows, exams, exam, refresh, fmtDate };
  },
  template: `
    <div>
      <page-header title="All examiner slots" />
      <select class="form-select mb-3" style="max-width: 360px" v-model="exam" @change="refresh">
        <option value="">All examinations</option>
        <option v-for="e in exams" :value="e.id" :key="e.id">{{ e.name }}</option>
      </select>
      <div class="card">
        <div class="table-responsive">
          <table class="table table-hover mb-0">
            <thead>
              <tr>
                <th>Examination</th>
                <th>Date</th>
                <th>Time</th>
                <th>Examiner</th>
                <th>Seats</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in rows" :key="s.id">
                <td>
                  <router-link :to="'/admin/exams/' + s.exam_id">{{ s.exam_name }}</router-link>
                </td>
                <td>{{ fmtDate(s.date) }}</td>
                <td>{{ s.start_time }}–{{ s.end_time }}</td>
                <td>{{ s.examiner_name }}</td>
                <td>{{ s.booked }}/{{ s.capacity }}</td>
                <td><status-badge :s="s.status" /></td>
              </tr>
              <tr v-if="!rows.length">
                <td colspan="6" class="text-center text-muted py-4">No slots</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `,
};

const AdminBookings = {
  components: { StatusBadge },
  setup() {
    const rows = ref([]),
      q = ref(''),
      status = ref('');
    const refresh = async () => {
      rows.value = await load(
        () => GET('/admin/bookings?q=' + encodeURIComponent(q.value) + '&status=' + status.value),
        []
      );
    };
    onMounted(refresh);
    return { rows, q, status, refresh, fmtDate };
  },
  template: `
    <div>
      <page-header title="All bookings" />
      <div class="row g-2 mb-3">
        <div class="col-md-6">
          <input
            class="form-control"
            placeholder="Search student, email, roll no, examination"
            v-model="q"
            @input="refresh"
          />
        </div>
        <div class="col-md-3">
          <select class="form-select" v-model="status" @change="refresh">
            <option value="">All statuses</option>
            <option>Booked</option>
            <option>Completed</option>
            <option>Cancelled</option>
          </select>
        </div>
      </div>
      <div class="card">
        <div class="table-responsive">
          <table class="table table-hover mb-0">
            <thead>
              <tr>
                <th>Student</th>
                <th>Examination</th>
                <th>Date</th>
                <th>Time</th>
                <th>Examiner</th>
                <th>Status</th>
                <th>Marks</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="b in rows" :key="b.id">
                <td>
                  {{ b.student_name }}
                  <div class="small text-muted">{{ b.student_email }}</div>
                </td>
                <td>
                  <router-link :to="'/admin/exams/' + b.exam_id">{{ b.exam_name }}</router-link>
                </td>
                <td>{{ fmtDate(b.date) }}</td>
                <td>{{ b.start_time }}</td>
                <td>{{ b.examiner_name }}</td>
                <td><status-badge :s="b.status" /></td>
                <td>{{ b.total_marks ?? "—" }}</td>
              </tr>
              <tr v-if="!rows.length">
                <td colspan="7" class="text-center text-muted py-4">No bookings</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  `,
};

const AdminSearch = {
  components: { StatusBadge },
  setup() {
    const q = ref(''),
      res = ref(null);
    const go = async () => {
      if (q.value.trim().length < 2) return;
      res.value = await load(() => GET('/admin/search?q=' + encodeURIComponent(q.value)), null);
    };
    return { q, res, go, fmtDate };
  },
  template: `
    <div>
      <page-header title="Search" />
      <form class="input-group mb-4" @submit.prevent="go">
        <input
          class="form-control"
          v-model="q"
          minlength="2"
          required
          placeholder="Students, examiners, examinations, bookings…"
        /><button class="btn btn-primary">Search</button>
      </form>
      <div v-if="res" class="row g-3">
        <div class="col-lg-6">
          <div class="card">
            <div class="card-body">
              <h6>Students ({{ res.students.length }})</h6>
              <div v-for="u in res.students" :key="u.id" class="small border-bottom py-1">
                {{ u.name }} · {{ u.email }} <span class="text-muted">{{ u.roll_no }}</span>
              </div>
            </div>
          </div>
        </div>
        <div class="col-lg-6">
          <div class="card">
            <div class="card-body">
              <h6>Examiners ({{ res.examiners.length }})</h6>
              <div v-for="u in res.examiners" :key="u.id" class="small border-bottom py-1">
                {{ u.name }} · {{ u.email }} <span class="text-muted">{{ u.department }}</span>
              </div>
            </div>
          </div>
        </div>
        <div class="col-lg-6">
          <div class="card">
            <div class="card-body">
              <h6>Examinations ({{ res.exams.length }})</h6>
              <div v-for="e in res.exams" :key="e.id" class="small border-bottom py-1">
                <router-link :to="'/admin/exams/' + e.id">{{ e.name }}</router-link> ·
                {{ e.course_code }} <status-badge :s="e.status" />
              </div>
            </div>
          </div>
        </div>
        <div class="col-lg-6">
          <div class="card">
            <div class="card-body">
              <h6>Bookings ({{ res.bookings.length }})</h6>
              <div v-for="b in res.bookings" :key="b.id" class="small border-bottom py-1">
                {{ b.student_name }} → {{ b.exam_name }} · {{ fmtDate(b.date) }} {{ b.start_time }}
                <status-badge :s="b.status" />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,
};

const AdminReports = {
  setup() {
    const files = ref([]),
      y = ref(new Date().getFullYear()),
      m = ref(new Date().getMonth() || 12);
    const refresh = async () => {
      files.value = await load(() => GET('/admin/reports'), []);
    };
    onMounted(refresh);
    const gen = async () => {
      await act(() => POST('/admin/reports/generate', { year: y.value, month: m.value }));
      setTimeout(refresh, 3000);
    };
    return { files, y, m, gen, refresh, openHtml };
  },
  template: `
    <div>
      <page-header title="Monthly examination reports" />
      <p class="text-muted">
        A Celery beat job generates this report on the 1st of every month and emails it to the admin.
        You can also trigger one now.
      </p>
      <div class="row g-2 mb-3" style="max-width: 520px">
        <div class="col">
          <input type="number" class="form-control" v-model.number="y" min="2000" max="2100" />
        </div>
        <div class="col">
          <select class="form-select" v-model.number="m">
            <option v-for="i in 12" :value="i" :key="i">Month {{ i }}</option>
          </select>
        </div>
        <div class="col-auto"><button class="btn btn-primary" @click="gen">Generate</button></div>
        <div class="col-auto">
          <button class="btn btn-outline-secondary" @click="refresh">Refresh</button>
        </div>
      </div>
      <div class="list-group" style="max-width: 520px">
        <a
          v-for="f in files"
          :key="f"
          class="list-group-item list-group-item-action cursor"
          @click="openHtml('/admin/reports/' + f)"
          >{{ f }}</a
        >
        <div v-if="!files.length" class="list-group-item text-muted">No reports generated yet</div>
      </div>
    </div>
  `,
};
