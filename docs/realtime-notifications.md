# Real-time updates and notifications

When a visit changes, everyone concerned sees it without reloading. Patients and doctors also get a saved notification, and patients get an email.

PostgreSQL holds all the data. Redis only passes messages on, so losing it delays updates but loses no bookings, records or notifications.

## Architecture

```mermaid
flowchart LR
    Browser -->|REST: every change| Daphne
    Daphne <-->|WebSocket: events| Browser
    Daphne -->|save| PG[(PostgreSQL)]
    Daphne -->|after commit: event| R0[(Redis db 0)]
    R0 --> Daphne
    Daphne -->|after commit: task| R1[(Redis db 1)]
    Beat[Celery Beat] -->|every 5 minutes| R1
    R1 --> Worker[Celery worker]
    Worker --> PG
    Worker -->|email| Mail[Console or SMTP]
    Worker -->|event| R0
```

| Part | Code |
|---|---|
| Events, publisher, groups, WebSocket consumer | [apps/realtime](../backend/apps/realtime) |
| Notifications, delivery, reminders, tasks, API | [apps/notifications](../backend/apps/notifications) |
| Celery application and schedule | [config/celery.py](../backend/config/celery.py), [config/settings.py](../backend/config/settings.py) |

[Design patterns](design-patterns.md) explains how the classes fit together.

## What happens after a change

```mermaid
sequenceDiagram
    participant S as Booking or queue service
    participant F as NotificationFacade
    participant P as PostgreSQL
    participant R as Redis
    participant C as Connected clients
    S->>P: Lock rows, check rules, save the change
    S->>F: announce(event, appointment)
    F->>P: Save notifications and mark emails as pending
    S->>P: Commit, which releases the locks
    F->>R: Publish events and queue email tasks
    R->>C: "Something changed"
    C->>S: Load the data again through REST
```

- The change and its notifications are saved together or not at all.
- Redis is used only after the commit, so no lock is held meanwhile. A rollback publishes nothing.
- If Redis fails, the error is logged and the request still succeeds. Each step gives up within about two seconds.

**Delivery is not guaranteed.** If the server stops between the commit and publishing, that event is lost. Clients therefore load their data again after every connection.

## WebSocket connection

Address: `/ws/events/`. The `Origin` header must be listed in `CORS_ALLOWED_ORIGINS`.

1. The client connects and sends `{"type": "authenticate", "token": "<access token>"}`.
2. The server checks the token exactly as the REST API does: signature, expiry, password change and active account.
3. The server loads the user, chooses their groups and replies `{"type": "ready"}`.
4. Events arrive as `{"type": "event", "event": {...}}`. The client may send `{"type": "ping"}`.

Anything else closes the connection.

**Why the first message?** Browsers cannot add an `Authorization` header to a WebSocket. A token in the URL could end up in logs. A single-use ticket would also work, but it needs another endpoint and more state in Redis. The cost of this approach is that the server briefly holds unauthenticated connections. They belong to no group and close after 5 seconds.

### Keeping access up to date

| Change | Result |
|---|---|
| Access token expires | Closed. The client refreshes its token and reconnects. |
| Password changed or account deactivated | Closed at once |
| Role or clinic changed | Removed from its groups and closed. The client loads the user again and reconnects with the new groups. |
| Logout | The client closes the connection |

Saving a user asks their connections to check themselves. Each connection also checks every 60 seconds, in case that message was lost or the user was changed with a bulk update.

| Close code | Meaning |
|---|---|
| 4400 | Unexpected message |
| 4401 | Not authenticated, or the token expired |
| 4403 | Access changed |
| 4500 | Redis or a check failed |

## Who receives what

| Group | Members |
|---|---|
| `user.<user id>` | Every connection of that user |
| `clinic.<clinic id>` | Receptionists of that clinic |
| `admins` | Admins |

Clients cannot ask for a group. Each change to a visit goes to the patient, the doctor, the clinic's receptionists and all admins.

```json
{
  "id": "c5c04d1d-1526-415a-8ea6-eea944922813",
  "type": "appointment.booked",
  "resource": "appointment",
  "resource_id": "1046d03e-b2a4-4478-8b02-c43cae782e97",
  "occurred_at": "2026-12-15T14:15:01.800801+00:00"
}
```

Events carry no names, reasons or clinical data. They only tell the client to load data that the REST API then checks.

| Event | Sent when |
|---|---|
| `appointment.booked`, `.confirmed`, `.cancelled`, `.rescheduled` | An appointment changes |
| `appointment.checked_in`, `appointment.no_show` | Reception records the visit |
| `queue.called`, `.skipped`, `.rejoined` | A queue entry changes |
| `queue.position_changed` | The number of patients ahead may have changed. Sent only to patients still waiting for that doctor. |
| `consultation.started`, `consultation.completed` | The doctor starts or finishes |
| `documentation.requested`, `.progress`, `.completed`, `.failed`, `.approved`, `.rejected` | An AI summary changes. Sent only to the assigned doctor. |
| `notification.created`, `notification.updated` | The user's own notifications change |

## Notifications

| Event | Patient | Patient's email | Doctor |
|---|---|---|---|
| Booked | Yes | Yes | Yes |
| Confirmed | Yes | Yes | No |
| Cancelled | Yes | Yes | Yes |
| Rescheduled | Yes | Yes | Yes |
| Reminder | Yes | Yes | No |
| Checked in | Yes | No | No |
| Called | Yes | No | No |
| Completed | Yes | No | No |

Receptionists and admins get live updates but no saved notifications. Messages contain only the doctor, patient name (for doctors), clinic and time. They never contain reasons or clinical details.

### API

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/notifications/` | Your notifications, newest first. Filter with `is_read`. Paginated. |
| GET | `/api/notifications/unread-count/` | Number of unread notifications |
| POST | `/api/notifications/{id}/mark-read/` | Mark one as read. Repeating it keeps the first read time. |
| POST | `/api/notifications/mark-all-read/` | Mark all of yours as read |

Every role reaches only its own notifications. Someone else's returns 404, even for admins.

### Preventing duplicates

`event_key` says what a notification is about, such as `reminder-1h:<appointment id>`. The database allows each key once for each user. A repeated task or a second scheduler therefore cannot create it again.

Being called has no key, because a patient who is skipped and called again should hear about it again. The queue rules already prevent repeats of the same call.

## Background tasks

| Task | Runs | Purpose |
|---|---|---|
| `send_notification_email` | After a commit | Send one email |
| `create_due_reminders` | Every 5 minutes | Create reminders that are due |
| `resend_pending_emails` | Every 5 minutes | Queue emails that were lost |
| `recover_summaries` | Every 5 minutes | Queue or give up AI summaries that were lost |
| `write_summary` | After a commit, in the `ai` queue | Run the [documentation agent](clinical-documentation-agent.md#background-jobs). It needs its own worker. |

Tasks receive only IDs and read current data from PostgreSQL.

### Reminders

A reminder is due 24 hours and 1 hour before a visit that is booked or confirmed.

- **Late scans:** the scan looks at every visit inside the window, not only those that became due since the last scan. A reminder missed while Beat was stopped is still sent. The 24-hour reminder is dropped once the visit is less than an hour away.
- **Late bookings:** a reminder that was already due when the visit was booked is not sent.
- **Cancelling and rescheduling:** the task locks the appointment and checks it again, using the same lock as cancelling. A rescheduled visit is a new appointment with its own reminders.

### Sending an email

1. The notification is saved with `email_status` `PENDING`.
2. A worker claims it with one `UPDATE` that sets `email_claimed_at`. Only one worker can succeed.
3. The worker checks the appointment again. A booking or confirmation email is skipped if the appointment has since been cancelled.
4. The result is saved as `SENT`, `SKIPPED` or `FAILED`.

| Problem | Result |
|---|---|
| Temporary failure, such as a timeout or a 4xx SMTP reply | Up to 5 retries, after 30 seconds to 8 minutes |
| Permanent failure, such as an unknown address or a 5xx reply | `FAILED`, with no retry |
| Redis is down when the task is queued | Found by the next scan |
| A worker stops while sending | Another worker takes over after 10 minutes |
| Not sent within 24 hours | `FAILED` |

**An email can arrive twice.** If a worker stops after the mail server accepts a message but before `SENT` is saved, the email is sent again. SMTP offers no way to prevent this. Equally, a visit cancelled in the moment between the check and sending can still produce an old email.

## Email settings

| Variable | Purpose |
|---|---|
| `EMAIL_BACKEND` | Defaults to the console, which prints in the worker's terminal |
| `EMAIL_DELIVERY_ENABLED` | Must be `True` before any backend that really sends is used |
| `EMAIL_HOST`, `EMAIL_PORT` | SMTP server |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | SMTP login. Keep them in `.env` only. |
| `EMAIL_USE_TLS`, `EMAIL_USE_SSL` | Use one, not both |
| `DEFAULT_FROM_EMAIL` | Sender |

With SMTP, addresses at `example.com` and other reserved domains are always skipped. Seeded accounts use `example.com`.

> Before enabling SMTP, check for real addresses in your development accounts. They would receive real emails.

## Redis settings

| Variable | Default | Purpose |
|---|---|---|
| `CHANNEL_REDIS_URL` | `redis://localhost:6379/0` | Events |
| `CELERY_BROKER_URL` | `redis://localhost:6379/1` | Tasks |

Homebrew's Redis accepts connections only from this computer. Tests use in-memory replacements and never contact Redis.

## Running it

See the [setup guide](setup.md#running-the-application) for the commands.

- Run **one** Beat process. A second one is harmless, because duplicates are prevented, but it wastes work.
- Any number of workers can run together.
- On macOS, use `--pool=threads`. Celery's default starts child processes by forking, which can crash with macOS system libraries. Threads suit tasks that mostly wait, like these, but share one CPU core for Python code. Use the default pool on Linux servers.

## Known limitations

- Events can be lost, and reconnecting recovers the current state, not the missed events.
- After a Redis outage, browsers can take up to 30 seconds to reconnect. They poll every 20 seconds meanwhile.
- Events sent to a browser are not stored. Receptionists and admins have no history of them.
- The 5-minute scans read through the notifications table. A very large table would need an index on pending emails.
- Messages are in English only, and users cannot turn emails or reminders off.
- There is no limit on connections for each user.
- Real SMTP delivery was tested only against a local fake server, not a mail provider.
