# Frontend architecture

The web application is a single-page React app in `frontend/`. It gives each role its own portal on top of the CareFlow API.

It is a learning project that uses fictional data. It is not ready for real medical care.

## Principles

- **The backend decides.** The app hides pages and buttons a user cannot use, but that is for convenience. Every rule and permission is enforced by the API.
- **Show what the API says.** After a change, the app loads the data again instead of guessing the new state.
- **Few dependencies.** React, React Router, Axios, Tailwind CSS, `lucide-react` for icons and Recharts for charts.

## Directory structure

```text
frontend/
├── src/
│   ├── components/
│   │   ├── common/     # Buttons, cards, dialogs, tables, loading and error states
│   │   ├── forms/      # Labelled inputs with hints and errors
│   │   └── layout/     # Public and portal layouts, navigation
│   ├── context/        # Signed-in user, toast messages
│   ├── features/       # Screens and parts shared by several roles
│   │   ├── analytics/
│   │   ├── appointments/
│   │   ├── documentation/
│   │   ├── notifications/
│   │   ├── queue/
│   │   ├── records/
│   │   └── schedule/
│   ├── hooks/          # Data loading, live updates, mutations, URL filters
│   ├── pages/          # One folder for each role, plus public and account
│   ├── routes/         # Route table and access rules
│   ├── services/       # Axios client, session, WebSocket and API calls
│   ├── types/          # API types
│   └── utils/          # Dates, errors, formatting, eligibility
└── tests/              # Node test runner
```

A component used by one page stays in `pages/`. One used by several roles goes in `features/`. One that knows nothing about clinics goes in `components/`.

## Routes

| Access | Routes |
|---|---|
| Public | `/`, `/login`, `/register`, `/unauthorized` |
| Patient | `/patient`, `/patient/doctors`, `/patient/doctors/:id/book`, `/patient/appointments`, `/patient/appointments/:id`, `/patient/queue`, `/patient/records`, `/patient/records/:id`, `/patient/account` |
| Doctor | `/doctor`, `/doctor/schedule`, `/doctor/appointments`, `/doctor/appointments/:id`, `/doctor/queue`, `/doctor/consultations/:id`, `/doctor/records`, `/doctor/records/:id`, `/doctor/analytics`, `/doctor/account` |
| Receptionist | `/receptionist`, `/receptionist/appointments`, `/receptionist/queue`, `/receptionist/account` |
| Admin | `/manage`, `/manage/appointments`, `/manage/queue`, `/manage/clinics`, `/manage/analytics`, `/manage/account` |

Every portal also has `notifications`. Any other address shows a "not found" page. Portal pages are loaded only when they are first opened.

`decideAccess()` in `routes/access.ts` holds the access rules:

- While the session is being restored, the app waits.
- Visitors go to `/login`, and return to the page they wanted after logging in.
- Users with another role see the "not for your account" page.

The role always comes from `/api/auth/me/`, never from a token.

## Workflows

| Role | Workflow |
|---|---|
| Patient | Register, find a doctor, book, reschedule or cancel, follow the queue token, read completed records and prescriptions |
| Doctor | Manage slots, call or skip patients, run the consultation, write the record and prescriptions, complete the visit. Optionally generate and review an AI summary. |
| Receptionist | Confirm, reschedule, cancel, check in, mark no-shows and follow the queue, for their own clinic |
| Admin | The same appointment and queue work for every clinic, plus the clinic directory and analytics. No clinical records. |

## Authentication

| Token | Where it is kept | Why |
|---|---|---|
| Access | Memory only | Gone when the page closes |
| Refresh | `sessionStorage` | Survives a reload, and is removed when the tab closes |

`services/session.ts` manages the tokens:

1. On load, a stored refresh token is exchanged for a new pair, and then the user is fetched.
2. When a request returns 401, the app refreshes the tokens and sends the request again once.
3. Requests that fail together share one refresh. This matters because each refresh token works only once.
4. If the refresh token is rejected, the session ends and the login page explains why. A network failure does not end the session.
5. Every request belongs to the session that started it. An answer that arrives after logout is never retried for the next user.

Logging out clears the tokens and user data at once, then asks the backend to revoke the refresh token. Changing the password ends every session.

**Trade-off:** a script injected into the page could read `sessionStorage`. Only an `HttpOnly` cookie prevents that, and it would need a change to the backend's authentication. The app never uses `dangerouslySetInnerHTML`, stores no clinical data in the browser, and logs no tokens or clinical data.

## API integration

- `apiClient.ts` is the only Axios instance. Each service file covers one part of the API.
- `useApi` loads data. It cancels requests that are no longer needed and ignores late answers.
- `useMutation` sends changes. It ignores a second submission while the first is running.
- `toApiError` turns every failure into one shape with a message and field errors. Server errors show a general message.
- **Conflicts (409):** someone else changed the data first. The app shows the backend's message and loads the current state. A failed booking reloads the free times.
- **Filters** are kept in the URL, so they survive a reload and the back button.
- **Dates** are always shown in Asia/Kolkata, whatever the device's time zone.

## Live updates

`services/realtime.ts` keeps one WebSocket for each tab, opened by the portal layout and closed on logout. The access token is its first message, never part of the address. See [real-time updates and notifications](realtime-notifications.md) for the server side.

Events carry no data to display. `useLiveReload` listens for the events that concern a page and loads its data again through REST:

- Events that arrive together cause one load. Events during a load cause one more afterwards.
- A hidden tab loads nothing, and catches up when it is shown.
- The consultation page waits while the doctor has unsaved changes.
- Every page loads again after a reconnection, because events may have been missed.

| State | Meaning |
|---|---|
| Live | Connected. No polling. |
| Reconnecting | Trying again, with growing and randomised delays of up to 30 seconds |
| Offline | No network, or several failed attempts. It keeps trying. |

**Expired tokens:** access tokens last 15 minutes, after which the server closes the connection. The app uses the same shared refresh as REST requests and reconnects.

**Dead connections:** a broken network does not always close a WebSocket, so the app sends a ping every 25 seconds and reconnects if nothing comes back.

### Polling fallback

While there is no live connection, queues, dashboards, appointment lists and notifications refresh every 20 seconds through `usePolling`. Polling stops when the connection returns, the tab is hidden, the page is left or the user logs out.

### Notifications

The bell in the header shows the unread count from the backend and the latest notifications. Each role has a full history at `/<role>/notifications`. Opening a notification marks it as read. Only a patient being called also shows a toast.

## Documentation agent

`DocumentationPanel` is on the consultation page and the doctor's record page. It uses the same WebSocket as everything else and loads summaries through REST.

- It shows the steps that the server has reported, never an estimated percentage.
- Generating waits until the record and prescriptions are saved, and is not offered while a job is running.
- Live updates pause while a draft is being edited, so they cannot replace the text. Leaving the consultation page with an unsaved draft asks first.
- A draft is marked as AI-generated until the doctor approves it.

See [Clinical Documentation Agent](clinical-documentation-agent.md) for the rules.

## Analytics

Recharts is downloaded only when an analytics page is opened. Each chart has its values in a table under "Show values". Dates and filters are kept in the URL. The pages do not update by themselves. See [analytics](analytics.md) for the definitions.

## Reusable components

| Component | Use |
|---|---|
| `AsyncContent` | Loading, error and retry states around loaded data |
| `DataTable` | A table that becomes cards on small screens |
| `Dialog`, `ConfirmDialog` | Native `<dialog>`, with focus handling and Escape |
| `StatusBadge` | The label and colour of every status |
| `Input`, `Select`, `Textarea` | Fields with a connected label, hint and error |
| `TokenTicket` | The queue token |
| `SlotPicker` | Free times, for booking and rescheduling |
| `QueueBoard` | The queue for doctors, receptionists and admins |
| `NotificationBell`, `NotificationList` | Unread count, recent notifications and history |

Layouts change at Tailwind's `lg` width (1024 px): the sidebar becomes a menu and tables become cards.

## Running it

The backend must be running, and its `CORS_ALLOWED_ORIGINS` must include the frontend's address.

```bash
cd frontend
npm ci
cp .env.example .env
npm run dev
```

| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Base URL of the API, such as `http://localhost:8000/api` |

```bash
npm test        # Access rules and shared token refresh
npm run lint
npm run build   # Also checks types
```

`npm test` uses Node's built-in test runner, which runs the TypeScript files directly.

## Known limitations

- **Upcoming appointments:** the patient's upcoming list loads at most 100. The API returns the latest first, so beyond 100 the soonest ones would be missing.
- **Schedule:** a doctor's week shows at most 100 slots. The page says when there are more.
- **Separate tabs:** each tab has its own login. A duplicated tab copies the refresh token, so one of the two is logged out when the token is next used.
- **Live updates:** without a connection, changes can take up to 20 seconds to appear.
- **Free times:** the booking page does not update while it is open. Choosing a time that was just taken shows a message and loads the times again.
- **Search:** staff cannot search appointments by patient name or department, because the API has no such filter.
- **Admin numbers:** the dashboard shows only counts for one day. Longer periods are on the analytics page.
- **Draft on the record page:** leaving that page with an unsaved draft does not ask first.
- **Doctor availability:** "Accepting bookings" can be changed only in Django Admin.
- **Completed records** cannot be corrected.
- **Tests** cover the access rules and token refresh, not the rendered pages.
