# Examiflow – Examination Management Portal (EMP) V2

Project folder: `Examiflow_23f2000816`

Flask (API) · Vue 3 (UI, CDN build, no CLI) · Bootstrap · SQLite · Redis (cache) · Redis + Celery (batch jobs).
Jinja2 is used **only** to serve the single entry page (`frontend/templates/index.html`); the entire UI is Vue.
All JS/CSS libraries are vendored in `frontend/static/vendor`, so the demo works offline.

## Run locally

```bash
cd backend
python -m venv venv && source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
# Redis must be running on localhost:6379  (e.g. `redis-server`)

python app.py                                           # terminal 1 -> http://localhost:5000
celery -A tasks.celery worker -l info                   # terminal 2  (Windows: add  -P solo)
celery -A tasks.celery beat -l info                     # terminal 3  (scheduled jobs)
python seed_demo.py                                     # optional demo data
python tests/smoke_test.py                              # optional end-to-end API test
```

* The SQLite DB is created programmatically on first start (`db.create_all()`), and the **single admin** is seeded in code:
  `admin@emp.local` / `Admin@123` (override with env vars `ADMIN_EMAIL`, `ADMIN_PASSWORD`).
* Demo users (after `seed_demo.py`), password `password123`: `asha@emp.local`, `vikram@emp.local` (examiners), `riya@emp.local`, `kabir@emp.local` (students).
* **Redis down?** The app still works – caching is skipped. Celery jobs (CSV export, report, result emails) need Redis.
* **Email:** defaults to a local SMTP debug server on `localhost:1025` (e.g. `python -m smtpd`-style / MailHog). If unreachable, each email is saved as HTML in `outbox/`. Configure real SMTP with `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_STARTTLS=1`.
* **Google Chat reminders:** set `GCHAT_WEBHOOK_URL`.
* Reminder time: `REMINDER_HOUR` / `REMINDER_MINUTE` (default 08:00 IST). Test any job instantly:
  `python -c "import tasks; print(tasks.daily_exam_reminders())"`

## How the rules are enforced (server side)

| Rule | Where |
|---|---|
| Role-based access (admin/examiner/student), unified `users` table, JWT (HS256, expiring; implemented with the standard library) | `utils.auth_required` |
| Slots only during the slot-creation period (admin flag **and** date window) | `models/exams.py::Exam.slot_window_open`, `routes/examiner.py` |
| Booking only during the booking period; cancel only before the booking deadline | `Exam.booking_window_open`, `routes/student.py` |
| One active booking per exam; no overbooking (atomic `UPDATE … WHERE available > 0`); auto **Full** | `routes/student.py::book`, `models/bookings.py::refresh_slot` |
| Slots editable/removable only before booking begins and while unbooked | `routes/examiner.py::_editable` |
| Examiner can evaluate only students in their own slots | `routes/examiner.py::_my_booking` |
| Admin: reschedule bookings, move students between examiners, change a slot's examiner | `routes/admin.py` |
| Results visible to students only after Admin publishes | `routes/student.py::_results` |
| History retained (cancel = status change; exams/courses with history can't be deleted) | all routes |

Weighted score = `Σ(marks_i / max_i × weightage_i) / Σweightage × exam max marks`.

## Redis caching (TTL `CACHE_TTL`=120 s, invalidated on writes)
`exams:list:*` (frequently accessed examinations), `schedule:<exam_id>` (examination schedules/slots), `rubrics:<exam_id>`.
Responses carry an `X-Cache: HIT|MISS` header so you can show caching in the demo.

## Celery jobs (`tasks.py`)
| Job | Type | Trigger |
|---|---|---|
| `daily_exam_reminders` – exam name, date/time, examiner, instructions → email + Google Chat + in-app | Scheduled | Daily (beat) |
| `monthly_report` – HTML report emailed to admin & saved in `reports/` | Scheduled | 1st of each month 06:00 (beat); Admin → Reports → *Generate* |
| `export_history_csv` – student's history CSV, then in-app alert | User-triggered | Student → My bookings → *Export history* |
| `send_result_emails` | Async | On result publication |

## ER diagram

![ER diagram of all tables, columns and relations](ER_Diagram.png)

Generated from the database models (11 tables, 16 relations). PK = primary key, FK = foreign key, UQ = unique, `(null)` = optional column. Crow's foot = many, double bar = one, circle = optional.

Text version of the relations (Mermaid):

```mermaid
erDiagram
  USERS ||--o{ BOOKINGS : "student books"
  USERS ||--o{ SLOTS : "examiner creates"
  USERS ||--o{ EVALUATIONS : "examiner/student"
  USERS ||--o{ NOTIFICATIONS : receives
  USERS ||--o{ EXPORTS : requests
  USERS }o--o{ EXAMS : "assigned via exam_examiners"
  COURSES ||--o{ EXAMS : has
  EXAMS ||--o{ RUBRICS : defines
  EXAMS ||--o{ SLOTS : has
  EXAMS ||--o{ BOOKINGS : has
  SLOTS ||--o{ BOOKINGS : holds
  BOOKINGS ||--o| EVALUATIONS : "evaluated by"
  EVALUATIONS ||--o{ EVALUATION_SCORES : contains
  RUBRICS ||--o{ EVALUATION_SCORES : scored
```

## API endpoints (all under `/api`, JSON, `Authorization: Bearer <token>`)

**Auth** `POST /auth/register` · `POST /auth/login` · `GET|PUT /auth/me`
**Common** `GET /courses` · `GET /exams?q=&type=&status=&course_id=` · `GET /exams/<id>` · `GET /exams/<id>/rubrics` · `GET /exams/<id>/schedule` · `GET /notifications` · `POST /notifications/read`
**Admin** `GET /admin/stats|analytics` · courses `POST /admin/courses`, `PUT|DELETE /admin/courses/<id>` · exams `POST /admin/exams`, `PUT|DELETE /admin/exams/<id>`, `POST /admin/exams/<id>/control` (open/close slots & booking), `PUT /admin/exams/<id>/examiners`, `POST /admin/exams/<id>/publish` · rubrics `POST /admin/exams/<id>/rubrics`, `PUT|DELETE /admin/rubrics/<id>` · `GET|POST /admin/examiners`, `GET /admin/students`, `PUT /admin/users/<id>` · `GET /admin/slots`, `PUT /admin/slots/<id>`, `PUT /admin/slots/<id>/examiner` · `GET /admin/bookings`, `PUT /admin/bookings/<id>/reschedule` · `GET /admin/search?q=` · `POST /admin/reports/generate`, `GET /admin/reports[/<file>]`
**Examiner** `GET /examiner/dashboard` · `GET /examiner/slots` · `POST /examiner/exams/<id>/slots` · `PUT|DELETE /examiner/slots/<id>` · `GET /examiner/bookings` · `GET /examiner/bookings/<id>/evaluation` · `POST /examiner/bookings/<id>/evaluate` · `POST /examiner/exams/<id>/complete`
**Student** `GET /student/dashboard` · `POST|GET /student/bookings` · `DELETE /student/bookings/<id>` · `GET /student/results` · `POST|GET /student/exports` · `GET /student/exports/<id>/download`

## Optional features included
ChartJS analytics (popular exams, examiner workload, booking trend) · responsive Bootstrap UI · installable PWA ("Add to desktop") · HTML5 + server-side validation · in-app notifications for booking/cancellation/reschedule/results · result emails · printable scorecard · overlap detection for examiner and student slots.

## Folder structure
```
Examiflow_23f2000816/                  <- root folder (unzips from Examiflow_23f2000816.zip)
├─ README.md
├─ backend/
│   ├─ app.py  config.py  extensions.py  utils.py  celery_app.py  tasks.py  seed_demo.py  requirements.txt
│   ├─ models/      users.py exams.py bookings.py evaluations.py notifications.py common.py
│   ├─ routes/      auth.py common.py admin.py examiner.py student.py
│   ├─ services/    notify.py reports.py
│   └─ tests/       smoke_test.py
└─ frontend/
    ├─ templates/   index.html            (Jinja2: entry point only)
    ├─ src/         api.js  app.js        (Vue app, router, API helpers)
    │   └─ components/  common.js admin.js examiner.js student.js   (Vue components)
    └─ static/      style.css manifest.json sw.js icon.svg  vendor/ (Vue, Vue Router, Bootstrap, ChartJS)
```
Vue is loaded from local files (no CLI/build step – "Vue CLI only if required"), so the components are `.js` files
that define Vue component objects instead of `.vue` single-file components.

## For your submission
You still need to write the ≤5-page project report (student details, approach, **AI/LLM declaration**, frameworks, ER diagram above, API list above, video link) and record the demo video. Make sure you can explain the code – the viva includes live changes.
