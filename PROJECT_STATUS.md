# Vidyadron implementation review

**Local development build. Public launch is pending.** [Open the website](http://localhost:3000) or see [startup, first administrator and configuration](README.md). The review covers all 34 pages of the three supplied PDFs and all 20 rows in the three exam images.

## Exam tables and Unified Education & Exam Platform Blueprint (1).pdf

The [directory](http://localhost:3000/exams) has 25 free study guides. The first 20 follow the images in order. The blueprint adds CUET UG, Naval Academy under NDA and the railway exam variants. Four Olympiad subjects each have pages for classes 1 through 12.

| Image rows | Directory entries | Preparation classes from the images |
| --- | --- | --- |
| 1–4 | MSCE, NMMS, JNVST, AISSEE | 4 and 7, 9–12, 6 and 9, 6 respectively |
| 5–7 | MTS, HBBVC, NTSE | 4–9, 4–9, 10 respectively |
| 8–11 | SARATHI, NDA, NEET UG, MHT CET PCB | 9–12 |
| 12 | NEET PG | After MBBS |
| 13–14 | JEE Main and Advanced, MHT CET PCM | 9–12 |
| 15–18 | CDS, UPSC, MPSC, SSC | 11 through undergraduate |
| 19 | Banking | Unspecified |
| 20 | Railway RRB | 11 through undergraduate |

These are preparation groups. Official eligibility and current dates must come from the organiser. CUET UG also has no supplied class band. [Catalogue tests](frontend/tests/catalog.test.mjs) check all 20 mappings.

| Blueprint phase | Available in this folder | Still pending |
| --- | --- | --- |
| 1. Foundation | About, privacy and terms pages, participation disclaimers, role permissions and guardian controls | Confirm the registered name, public contacts, consent procedures, commercial permissions, tax treatment and policies. |
| 2. Student and exam platform | Free [practice](http://localhost:3000/mock-tests), searchable directory, reusable question sets, timed mocks, solutions, section scores, participation credits and verified certificates | Supply licensed past papers, checked answers, actual schedules and the approved launch catalogue. The demo covers one maths paper and three trials. |
| 3. Schools and education partners | Institution registration, student linking, bulk enrolment, shared school results, exam packs and optional flat school prices. Partners use the same portal as schools. | Confirm partner agreements and onboard verified institutions. Distribution runs inside Vidyadron. No external partner feed is configured. |
| 4. Regional expansion | English, [Marathi](http://localhost:3000/exams?lang=mr) and [Hindi](http://localhost:3000/exams?lang=hi) interfaces, study guides, generated school materials, language-specific homepage content and resources. | Native proofreading, translated authored material, verified state notices, office contacts and branch operations are pending. |

## Vidyadron v1.pdf

| Area | Working implementation | Operational limits |
| --- | --- | --- |
| Accounts | One [dashboard](http://localhost:3000/dashboard) for students, school administrators, coordinators, coaches and administrators. Staff applications remain inactive until approved. Suspension ends existing sessions. Staff reviews are recorded and inactive applications can be archived. | Provision the first admin using the [operator instructions](README.md#provision-verified-staff). No shared admin password. Registration checks for duplicate email or mobile without a public account lookup. |
| Online exams | Draft editing, CSV/XLSX imports, source and solution fields, question reuse, server timer, autosave, optional proctoring, automatic marks, history, anonymous student leaderboards, automatic eligibility and selection, manual nominations and QR participation certificates. See [selection rules](README.md#leaderboards-and-selection). | The last saved answers survive Redis expiry. If the browser closes, expired attempts are graded on a subsequent visit or rankings request. Schedule text is informational. Published papers are locked. Enabling solutions reveals answers after submission, even on a paper with retakes. |
| Offline exams | [School kits](http://localhost:3000/downloads), linked account enrolment, roll numbers, printable admit cards, email links, offline mark imports and the same results portal. | Marks require registered students and valid access. Reimporting marks updates prior scores. Verify the file before submission. |
| Sports | [Event pages](http://localhost:3000/sports), individual and school entries, category and age group, QR passes, staff check-in, scores, medals, talent tags and coach assignments. | At a disconnected venue, staff compare passes to a private printed roster. Staff record attendance online when connected. No automatic offline sync. |
| Digital sales | [Store](http://localhost:3000/store), exam entries, mock packs, past-paper PDFs and sports fees. Verified Razorpay captures grant access. Buyer confirmations and an admin ledger export separate test and live transactions. | A school licence covers linked students for the purchased product. Enter approved prices before publishing or opening registration. Real payments have not been taken. |
| Content | The [Website tab](http://localhost:3000/dashboard?tab=content) controls notices, three banners, gallery, branches, programmes, regional exam notices and kit replacements. | Use approved materials only. Hide outdated items manually. Previously issued signed URLs can work for up to five minutes. |
| Infrastructure | Next.js, FastAPI, Alembic, PostgreSQL, Redis, ReportLab and configurable storage, mail, challenge and payment integrations. Latin and Devanagari names are supported in generated PDFs. | The existing PostgreSQL 16 volume was retained. The sample repository layout mentions version 18. Plan and test a database upgrade separately. Hosting and provider quotas have not been verified. |

## English_Translation_Rules_and_Conditions_Foundation (1).pdf

The 19 chapters cover education, sport, social programmes, confidentiality, governance and financial controls. The [About page](http://localhost:3000/about), [privacy notice](http://localhost:3000/privacy), [terms](http://localhost:3000/terms), merit rules, restricted results and payment records reflect the website requirements. Vidyadron is the brand. The constitution leaves the official name blank and uses several names. No registration, government qualification or accreditation is claimed.

Accounts registered as under 18 require guardian approval. With email verification configured, separate single-use codes cover registration, linking each school, enabling school result sharing and sharing each event with an assigned coach. Withdrawal does not need a code. Schools receive pass details without private trial evaluations. Local development without email relies on attestation. Age and guardian identity still need an operational verification process.

Trustee appointments, meetings, votes, formal membership, branch authority, audited accounts, fundraising, real-world welfare programmes and other trustee duties remain organisational work. Dashboard roles and transaction exports do not establish compliance.

## Verification and release

- The management release passed 36 backend tests and four frontend tests, TypeScript and a production build with 90 generated pages. The directory regression ran 30 rapid inputs, including class filtering, URL checks, navigation and clearing in English, Marathi and Hindi.
- Edge dashboard checks included simulated responses and a separate run against the FastAPI application with disposable SQLite, test identities and simulated Redis. The integrated run covered draft creation, editing, publication, student submission, shortlisting, administrator approval and the student's final status. It also covered sports, product and resource management. An explicit UTC deadline fixed early submission when SQLite returned a timezone-free timestamp.
- The new migration is `0015_management`. It was rehearsed on a disposable schema and its PostgreSQL SQL was generated offline. No production or user database was migrated. Run the normal launcher before using this release with existing local data.
- Before accepting real records, configure production secrets, HTTPS, private encrypted storage, database backups and restore testing. Review permissions, withdrawal handling and retention. Test real guardian delivery, password recovery, Turnstile, R2, Razorpay checkout and webhooks in staging, camera behaviour and an actual venue check-in. Provider mocks and local checks do not establish production readiness.
