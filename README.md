# Vidyadron

Next.js, React, TypeScript, Tailwind and TanStack Query serve the public website and five role dashboards. FastAPI uses PostgreSQL 16, Redis 7 and Alembic. School and athlete documents use ReportLab.

See [the document review and remaining work](PROJECT_STATUS.md) for feature coverage, verification and launch requirements.

## Restart this installation

From the project root in PowerShell, run the following and leave the terminal open.

```powershell
.\backend\.venv\Scripts\python.exe dev.py
```

Open [Vidyadron](http://localhost:3000). The launcher starts Docker Desktop if needed, waits for the local database and Redis, applies migrations and starts both servers. It only accepts the local development database on port 5434. Use Ctrl+C to stop the servers. Restart after changing backend code.

## Run locally on Windows

Use Docker Desktop, Python 3.12+ and Node 22.13+ with npm. Use these commands from the project root. Existing configuration files are preserved.

```powershell
if (!(Test-Path .env)) { Copy-Item .env.example .env }
if (!(Test-Path backend/.env)) { Copy-Item .env backend/.env }
docker compose up -d --wait
Set-Location backend
if (!(Test-Path .venv/Scripts/python.exe)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m scripts.seed_demo_exam
.\.venv\Scripts\python.exe -m scripts.seed_demo_sports
.\.venv\Scripts\python.exe -m uvicorn app.main:app --env-file .env --port 8000
```

In another terminal at the project root, run

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run dev
```

On macOS or Linux, use `cp` for missing environment files, `python3 -m venv .venv`, `.venv/bin/python` for the backend commands and `npm` for the frontend. The demo seeds are optional and safe to repeat. Skip them on a public deployment.

Open [the site](http://localhost:3000), [health check](http://localhost:8000/health) or [API docs](http://localhost:8000/docs). Use localhost consistently for login and downloads. The local Docker services bind to 127.0.0.1 on ports 5434 for PostgreSQL and 6380 for Redis. Stop the servers with Ctrl+C and run `docker compose stop` to preserve data.

## Leaderboards and selection

The migration `0015_management` runs on the next normal development start. Back up an existing database before migration. It adds fields for revision checks, archives, selection, staff history and question translations. Existing papers start with automated selection disabled.

1. In [Academics](http://localhost:3000/dashboard), administrators can create a draft, preview questions without scoring an attempt, then publish a saved revision. Add Marathi and Hindi question text and all four choices in matching order when available. An absent translation displays the original. Editing a published paper requires **Copy to new draft**. The copy has no registrations, payments, results, schedule or eligibility rules.
2. As an admin, open [Leaderboard](http://localhost:3000/dashboard?tab=leaderboard), choose a published paper and open **Set eligibility and selection**. The same controls are available under **Academics → Merit list**. Enter a programme, minimum score as a percentage of total marks, number of completed papers and seat count. Optional criteria include overall rank, online accuracy and class. Empty class selections cover all classes. Online accuracy is correct answers divided by attempted questions, with zero accuracy for no answers. Offline imports do not record how many questions were attempted.
3. Each active registered student has one place per paper, determined by best score, fewer wrong answers, earlier submission, then account and attempt IDs. Distinct completed papers count once. Minimum thresholds are inclusive. Eligibility applies to overall results across all time. The first eligible students up to the seat limit are automatically selected, or shortlisted if approval is required. Other eligible students are waitlisted. Manual scholar nominations remain separate.
4. Check the list before using **Approve and finalise list**. The server checks the ordered IDs again and rejects changes or active attempts. Finalisation permanently freezes the selected IDs. Later results can still change rank. For selections that must close at a deadline, stop registrations and resolve pending attempts before confirming. Keep solutions off on competitive retake papers. Eligibility here is based on performance and does not verify external scholarship conditions.
5. Students can open [Leaderboard](http://localhost:3000/dashboard?tab=leaderboard) after a result is recorded. They see their own status, personal best, recent marks and anonymous positions for the top ten and nearby ranks. Filters cover the overall group, student's own grade, school and state. Weekly and monthly comparisons start at Monday midnight and the first of the month in India. Previous rank is calculated just before the student's latest submission. Display names, IDs and contact details of other students are excluded.

## Managing published records

- Withdraw a paper to stop new starts and registrations. Registered students keep access to their results and certificates. Republishing restores the same locked paper. Only unused drafts can be permanently deleted. Remove any unused product association first. Papers with orders stay accessible to buyers. Pause sales through Store.
- Use **Sports** to edit future trials, cancel or restore events, change registration availability and withdraw or restore scores. Restoring an event leaves registration closed. A cancellation does not process refunds.
- **Store → Product inventory** lists products even while awaiting content. Change prices or delete unused products before the first order. Once there are orders, pause or resume sales while preserving receipts and access.
- Use **Website → Resource library** to search, preview visible files, hide, replace or archive items. Publishing a replacement archives the earlier version and keeps its ID in the history. An omitted replacement file reuses the asset. Archiving is reversible. Use **Staff** to review and suspend applicants, filter by status, inspect new review history or archive inactive reviewed applications.
- The language selector remembers the browser preference. Direct links can use [Marathi](http://localhost:3000/?lang=mr), [Hindi](http://localhost:3000/?lang=hi) or [English](http://localhost:3000/?lang=en). Homepage editions are independent. Set each publication's language or share it across languages. Uploaded files keep their original content.

## Try the workflows

- Browse [exam guides](http://localhost:3000/exams) and try the [anonymous quiz](http://localhost:3000/mock-tests). Class ranges describe preparation groups from the supplied sheets. Banking and CUET-UG have no specified range. Verify organiser notices independently. Directory entries do not enrol visitors in third-party exams.
- Register as a student. Use **Academics** to start or resume a published paper, review attempts and section results, download a participation certificate or connect a school. Overall rank uses the best attempt per person, ordered by score, fewer wrong answers, earlier submission and IDs. Optional state and current school determine subgroup ranks. Each completed paper counts once for participation credit.
- The timer starts when you start the paper. Proctored papers request fullscreen. Optional camera detection runs in the browser and needs access to the MediaPipe model and WASM assets. Three strikes submit the paper. The server accepts answers only before expiry.
- Register a school or partner and share its dashboard code with students. After each student connects, upload the [school kit](http://localhost:3000/downloads) list with header `email`. Print admit cards. Admins can import offline marks with header `email,score,wrong_count` for enrolled students with valid paid or school access where applicable. Existing marks for that exam and email are updated. Sharing best marks and school rank is optional. Disconnecting ends school access.
- Import UTF-8 CSV or single-sheet XLSX files with plain values, up to 2 MB and 1,000 data rows. The question editor accepts 500 rows with header `section,prompt,a,b,c,d,correct,marks,source,explanation`. Use A through D for the correct choice. The final two columns are optional. Review imported questions and their sources before saving.
- Visit [sports](http://localhost:3000/sports) for demo athletics, chess and badminton trials. Register individually or through a connected school. A QR pass opens staff check-in. Print the private roster for an offline venue and enter attendance when connected. Administrators can publish scores, medals, talent tags and coach assignments after check-in. Coach access requires permission.
- Admins can edit drafts, reuse questions, publish papers, review merit lists and nominate scholars. The paper mode is fixed on creation. Schedule text on admit cards is informational. Enable solution review for practice papers only, since answers are then available after submission, including before a retake.
- In **Store**, create a paid product **before** publishing its paper or opening its event. Optional flat school prices cover linked students for that paper, pack or trial. Buyers can download payment confirmations. Admins can export a payment ledger by calendar year in India time.
- In **Website**, manage the homepage, community programmes, branches, gallery, banners and school downloads. For a state exam notice, choose the state, category and preparation classes, add the organiser and date, and attach the approved PDF. Search by state name in the [directory](http://localhost:3000/exams). Hide outdated notices manually.

## Provision verified staff

Coordinators and coaches can [apply for staff access](http://localhost:3000/register?type=staff). Their accounts remain inactive until an administrator verifies the applicant and approves access under [Staff](http://localhost:3000/dashboard?tab=staff). Suspending an application invalidates its current sessions.

For the **first administrator**, register a dedicated adult account through student signup. A trusted operator must independently verify account ownership and authority, then run the first command below from `backend` using the registered email. The other two commands are alternatives for existing accounts. Each change invalidates old sessions.

```powershell
.\.venv\Scripts\python.exe -m scripts.grant_role operator@example.org ADMIN
.\.venv\Scripts\python.exe -m scripts.grant_role coach@example.org COACH_ACADEMY
.\.venv\Scripts\python.exe -m scripts.grant_role school@example.org COORDINATOR
```

Admin and coach accounts start as students. Coordinators start as school administrators. There are no shared staff passwords.

## Services and deployment

The API loads `backend/.env` with the launch command above. For Alembic and standalone scripts, export `DATABASE_URL` in the shell if using any database other than the local default. Set public variables in `frontend/.env.local` or your frontend hosting settings before building.

- Use a unique private `JWT_SECRET` of at least 32 characters in production. Keep it stable for certificate verification. Set `APP_ENV=production`, HTTPS, `FRONTEND_ORIGIN`, `NEXT_PUBLIC_API_URL`, `DATABASE_URL` and `REDIS_URL`. Use same-site web and API hosts for the session cookie, encrypted provider connections and private storage.
- Set `RESEND_API_KEY` and `RESEND_FROM_EMAIL` for confirmations, receipts, admit card links, password resets and guardian codes. Local development without email relies on attestation. Production requires separate codes for under-18 registration, school connection, exam result sharing and coach sharing per event. Codes expire after ten minutes. Withdrawal needs no code. Age and guardian identity still require review before accepting real student data.
- Set both `TURNSTILE_SECRET_KEY` and `NEXT_PUBLIC_TURNSTILE_SITE_KEY` to enable public form challenges.
- Set `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET` and `RAZORPAY_WEBHOOK_SECRET`. Subscribe to `payment.captured` at `/api/v1/commerce/webhook`. Test keys work in development, live keys in production. Signed captures grant digital access after order, currency and amount checks. The store is empty until an admin adds content.
- Set `R2_ENDPOINT_URL`, `R2_BUCKET_NAME`, `R2_ACCESS_KEY_ID` and `R2_SECRET_ACCESS_KEY` for private object storage. Upload licensed previous-year PDFs with content type `application/pdf` under `pyq/`. Paid downloads require R2. Signed links expire in five minutes, including links already issued before a publication is hidden. Generated documents can be downloaded locally without storage. The bundled PDF font supports Latin and Devanagari names. See the [font licence](backend/app/fonts/LICENSE_FONT).
- Public uploads allow PDFs and still JPG, PNG or WebP images up to 5 MB. Images are limited to 12 megapixels and converted to WebP. Development without R2 saves files under `backend/.uploads/`. Back up those files separately from the database. Use only reviewed, authorised materials. PDF format checks do not scan for malware.
- The supplied constitution leaves the legal name blank and lists conflicting names. Vidyadron is the site brand. Confirm the registered entity, permissions, policies, payment terms, licensed materials and event details before a public launch. The site makes no accreditation claims.

## Checks

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m alembic check
Set-Location ../frontend
npm.cmd test
npm.cmd run typecheck
npm.cmd run build
```

After the build, run `node tests/directory.browser.cjs` in `frontend` with an existing Playwright installation on the Node module path and Edge available. The test starts its own loopback server and intercepts API requests. It checks rapid typing in all three languages at sixfold CPU slowdown, then checks admin rankings, decision filters and student privacy. For a locally installed Chrome browser set `BROWSER_CHANNEL=chrome`.

[Homepage artwork and prompts](frontend/ARTWORK.md)
