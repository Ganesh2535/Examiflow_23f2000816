const ExaminerDashboard = {
  components: { StatusBadge },
  setup() {
    const d = ref(null);
    const refresh = async () => {
      d.value = await load(() => GET('/examiner/dashboard'), null);
    };
    onMounted(refresh);
    const complete = async (e) => {
      if (
        confirm('Mark your part of "' + e.name + '" as completed?') &&
        (await act(() => POST('/examiner/exams/' + e.id + '/complete')))
      )
        refresh();
    };
    return { d, complete, fmtDate };
  },
  template: `
    <div v-if="d">
      <page-header title="Examiner dashboard" subtitle="Your examinations, slots and evaluations" />
      <div class="row g-3 mb-4">
        <div class="col-6 col-md-3">
          <stat-card label="Assigned examinations" :value="d.exams.length" icon="📝" tone="purple" />
        </div>
        <div class="col-6 col-md-3">
          <stat-card label="Slots created" :value="d.slots_created" icon="🗓️" tone="blue" />
        </div>
        <div class="col-6 col-md-3">
          <stat-card label="Booked students" :value="d.booked_students" icon="🎓" tone="green" />
        </div>
        <div class="col-6 col-md-3">
          <stat-card
            label="Pending evaluations"
            :value="d.pending_evaluations"
            icon="⏳"
            tone="orange"
          />
        </div>
      </div>
      <div class="row g-3">
        <div class="col-lg-7">
          <div class="card">
            <div class="card-body">
              <h6>Assigned examinations</h6>
              <div class="table-responsive">
                <table class="table align-middle mb-0">
                  <thead>
                    <tr>
                      <th>Examination</th>
                      <th>Status</th>
                      <th>Slot creation</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr v-for="e in d.exams" :key="e.id">
                      <td>
                        {{ e.name }}
                        <div class="small text-muted">{{ e.course_code }} · {{ e.exam_type }}</div>
                      </td>
                      <td><status-badge :s="e.status" /></td>
                      <td>{{ e.slot_window_open ? "Open" : "Closed" }}</td>
                      <td class="text-end text-nowrap">
                        <router-link class="btn btn-sm btn-outline-primary me-1" to="/examiner/slots"
                          >Slots</router-link
                        >
                        <button
                          class="btn btn-sm btn-outline-success"
                          @click="complete(e)"
                          :disabled="e.status === 'Completed'"
                        >
                          Mark completed
                        </button>
                      </td>
                    </tr>
                    <tr v-if="!d.exams.length">
                      <td colspan="4" class="text-muted text-center">No examinations assigned yet</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        </div>
        <div class="col-lg-5">
          <div class="card">
            <div class="card-body">
              <h6>Upcoming slots</h6>
              <div v-for="s in d.upcoming" :key="s.id" class="border-bottom py-2 small">
                <b>{{ s.exam_name }}</b
                ><br />{{ fmtDate(s.date) }} {{ s.start_time }}–{{ s.end_time }} · {{ s.booked }}/{{
                  s.capacity
                }}
                booked
              </div>
              <div v-if="!d.upcoming.length" class="text-muted small">Nothing upcoming</div>
            </div>
          </div>
        </div>
      </div>
    </div>
  `,
};

const ExaminerSlots = {
  components: { AppModal, StatusBadge },
  setup() {
    const exams = ref([]),
      eid = ref(null),
      slots = ref([]),
      modal = ref(false),
      f = reactive({});
    const cur = computed(() => exams.value.find((e) => e.id === eid.value));
    const refresh = async () => {
      if (eid.value)
        slots.value = await load(() => GET('/examiner/slots?exam_id=' + eid.value), []);
    };
    onMounted(async () => {
      exams.value = await load(() => GET('/exams'), []);
      eid.value = exams.value[0]?.id || null;
      refresh();
    });
    const edit = (s) => {
      Object.assign(
        f,
        { id: null, date: '', start_time: '', end_time: '', capacity: 1, meeting_link: '' },
        s ? { ...s, meeting_link: s.meeting_link || '' } : {}
      );
      modal.value = true;
    };
    const save = async () => {
      const body = { ...f, meeting_link: nz(f.meeting_link) };
      const r = await act(() =>
        f.id
          ? PUT('/examiner/slots/' + f.id, body)
          : POST('/examiner/exams/' + eid.value + '/slots', body)
      );
      if (r) {
        modal.value = false;
        refresh();
      }
    };
    const remove = async (s) => {
      if (confirm('Remove this slot?') && (await act(() => DEL('/examiner/slots/' + s.id))))
        refresh();
    };
    const today = new Date().toISOString().slice(0, 10);
    return { exams, eid, cur, slots, modal, f, refresh, edit, save, remove, today, fmtDate };
  },
  template: `
    <div>
      <page-header title="My slots" />
      <div class="d-flex flex-wrap gap-2 mb-3 align-items-center">
        <select class="form-select" style="max-width: 360px" v-model="eid" @change="refresh">
          <option v-for="e in exams" :value="e.id" :key="e.id">
            {{ e.name }} ({{ e.course_code }})
          </option>
        </select>
        <status-badge v-if="cur" :s="cur.status" />
        <button
          class="btn btn-primary ms-auto"
          @click="edit()"
          :disabled="!cur || !cur.slot_window_open"
        >
          + New slot
        </button>
      </div>
      <div v-if="cur && !cur.slot_window_open" class="alert alert-warning py-2">
        Slot creation is currently closed for this examination.
      </div>
      <div class="card">
        <div class="table-responsive">
          <table class="table mb-0 align-middle">
            <thead>
              <tr>
                <th>Date</th>
                <th>Time</th>
                <th>Seats</th>
                <th>Meeting link</th>
                <th>Status</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in slots" :key="s.id">
                <td>{{ fmtDate(s.date) }}</td>
                <td>{{ s.start_time }}–{{ s.end_time }}</td>
                <td>{{ s.booked }}/{{ s.capacity }}</td>
                <td class="small text-truncate" style="max-width: 200px">
                  {{ s.meeting_link || "—" }}
                </td>
                <td><status-badge :s="s.status" /></td>
                <td class="text-end text-nowrap">
                  <button
                    class="btn btn-sm btn-outline-primary me-1"
                    :disabled="!s.editable"
                    @click="edit(s)"
                  >
                    Edit
                  </button>
                  <button
                    class="btn btn-sm btn-outline-danger"
                    :disabled="!s.editable"
                    @click="remove(s)"
                  >
                    Remove
                  </button>
                </td>
              </tr>
              <tr v-if="!slots.length">
                <td colspan="6" class="text-center text-muted py-4">No slots yet</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <p class="small text-muted mt-2">
        Slots can be edited or removed only until student booking begins.
      </p>
      <app-modal v-if="modal" :title="f.id ? 'Edit slot' : 'New slot'" @close="modal = false"
        ><form @submit.prevent="save" class="row g-3">
          <div class="col-12">
            <label class="form-label">Date</label
            ><input type="date" class="form-control" :min="today" v-model="f.date" required />
          </div>
          <div class="col-6">
            <label class="form-label">Start time</label
            ><input type="time" class="form-control" v-model="f.start_time" required />
          </div>
          <div class="col-6">
            <label class="form-label">End time</label
            ><input type="time" class="form-control" v-model="f.end_time" required />
          </div>
          <div class="col-md-4">
            <label class="form-label">Capacity</label
            ><input
              type="number"
              min="1"
              max="500"
              class="form-control"
              v-model.number="f.capacity"
              required
            />
          </div>
          <div class="col-md-8">
            <label class="form-label">Meeting link (optional)</label
            ><input type="url" class="form-control" v-model="f.meeting_link" placeholder="https://" />
          </div>
          <div class="col-12 text-end"><button class="btn btn-primary">Save</button></div>
        </form></app-modal
      >
    </div>
  `,
};

const ExaminerBookings = {
  components: { AppModal, StatusBadge },
  setup() {
    const exams = ref([]),
      eid = ref(''),
      rows = ref([]),
      ev = ref(null),
      marks = reactive({}),
      remarks = ref('');
    const refresh = async () => {
      rows.value = await load(
        () => GET('/examiner/bookings' + (eid.value ? '?exam_id=' + eid.value : '')),
        []
      );
    };
    onMounted(async () => {
      exams.value = await load(() => GET('/exams'), []);
      refresh();
    });
    const open = async (b) => {
      const d = await load(() => GET('/examiner/bookings/' + b.id + '/evaluation'), null);
      if (!d) return;
      ev.value = d;
      remarks.value = d.evaluation?.remarks || '';
      d.rubrics.forEach((r) => {
        marks[r.id] = d.evaluation?.scores.find((s) => s.rubric_id === r.id)?.marks ?? '';
      });
    };
    const locked = computed(
      () =>
        ev.value &&
        ev.value.booking.exam_id &&
        ev.value.evaluation?.status === 'Submitted' &&
        exams.value.find((e) => e.id === ev.value.booking.exam_id)?.results_published
    );
    const preview = computed(() => {
      if (!ev.value) return 0;
      const rs = ev.value.rubrics,
        tw = rs.reduce((a, r) => a + r.weightage, 0);
      const frac = tw
        ? rs.reduce((a, r) => a + ((Number(marks[r.id]) || 0) / r.max_marks) * r.weightage, 0) / tw
        : 0;
      return (frac * ev.value.booking.max_marks).toFixed(2);
    });
    const save = async (submit) => {
      const body = {
        submit,
        remarks: remarks.value,
        scores: ev.value.rubrics
          .filter((r) => marks[r.id] !== '')
          .map((r) => ({ rubric_id: r.id, marks: marks[r.id] })),
      };
      if (await act(() => POST('/examiner/bookings/' + ev.value.booking.id + '/evaluate', body))) {
        ev.value = null;
        refresh();
      }
    };
    return { exams, eid, rows, ev, marks, remarks, refresh, open, save, preview, locked, fmtDate };
  },
  template: `
    <div>
      <page-header title="Booked students &amp; evaluation" />
      <select class="form-select mb-3" style="max-width: 360px" v-model="eid" @change="refresh">
        <option value="">All examinations</option>
        <option v-for="e in exams" :value="e.id" :key="e.id">{{ e.name }}</option>
      </select>
      <div class="card">
        <div class="table-responsive">
          <table class="table table-hover mb-0 align-middle">
            <thead>
              <tr>
                <th>Student</th>
                <th>Examination</th>
                <th>Date</th>
                <th>Time</th>
                <th>Evaluation</th>
                <th>Marks</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="b in rows" :key="b.id">
                <td>
                  {{ b.student_name }}
                  <div class="small text-muted">{{ b.roll_no }}</div>
                </td>
                <td>{{ b.exam_name }}</td>
                <td>{{ fmtDate(b.date) }}</td>
                <td>{{ b.start_time }}</td>
                <td><status-badge :s="b.evaluation_status" /></td>
                <td>{{ b.total_marks ?? "—" }}/{{ b.max_marks }}</td>
                <td class="text-end">
                  <button class="btn btn-sm btn-primary" @click="open(b)">
                    {{ b.evaluation_status === "Submitted" ? "View" : "Evaluate" }}
                  </button>
                </td>
              </tr>
              <tr v-if="!rows.length">
                <td colspan="7" class="text-center text-muted py-4">No students booked yet</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
      <app-modal
        v-if="ev"
        :title="'Evaluate: ' + ev.booking.student_name"
        size="modal-lg"
        @close="ev = null"
      >
        <div class="small text-muted mb-3">
          {{ ev.booking.exam_name }} · {{ fmtDate(ev.booking.date) }} {{ ev.booking.start_time }}
        </div>
        <form @submit.prevent="save(true)">
          <fieldset :disabled="locked">
            <div class="row g-2 mb-2" v-for="r in ev.rubrics" :key="r.id">
              <div class="col-md-7">
                <b>{{ r.criterion }}</b> <span class="text-muted small">(weight {{ r.weightage }})</span>
                <div class="small text-muted">{{ r.description }}</div>
              </div>
              <div class="col-md-5">
                <div class="input-group">
                  <input
                    type="number"
                    class="form-control"
                    min="0"
                    :max="r.max_marks"
                    step="any"
                    v-model="marks[r.id]"
                  /><span class="input-group-text">/ {{ r.max_marks }}</span>
                </div>
              </div>
            </div>
            <div class="alert alert-info py-2">
              Total (weighted): <b>{{ preview }}</b> / {{ ev.booking.max_marks }}
            </div>
            <label class="form-label">Remarks / feedback</label
            ><textarea class="form-control mb-3" rows="3" v-model="remarks"></textarea>
            <div class="text-end">
              <button type="button" class="btn btn-outline-secondary me-2" @click="save(false)">
                Save draft</button
              ><button class="btn btn-success">Submit evaluation</button>
            </div>
          </fieldset>
        </form>
        <div v-if="locked" class="text-muted small mt-2">
          Results are published; this evaluation is locked.
        </div></app-modal
      >
    </div>
  `,
};
