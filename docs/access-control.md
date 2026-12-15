# CareFlow access control

Authentication identifies the user, using the access token. Authorization decides what that user may do. This document covers authorization.

There are four roles: Patient, Doctor, Receptionist and Admin. The role is stored in `User.role` and read from the database on every request. It is never taken from the token or the request data, so a role change applies at once, even to tokens already issued.

## What exists today

| Status | Scope |
|---|---|
| **Implemented and tested** | Role permission classes, scoped querysets and the object-level check |
| **Enforced by APIs** | Browsing, available slots, availability management and appointments, in [appointment booking](appointment-booking.md). Check-in, queues, medical records and prescriptions, in [patient care](patient-care.md). Notifications and WebSocket events, in [real-time updates and notifications](realtime-notifications.md). AI summaries, in [Clinical Documentation Agent](clinical-documentation-agent.md). Statistics, in [analytics](analytics.md). |

## Two questions for every request

| Question | Tool | If refused |
|---|---|---|
| May this role perform this operation? | Permission classes in [permissions.py](../backend/apps/accounts/permissions.py) | 403, or 401 if not logged in |
| Can this user reach this record? | Scoped querysets in [authorization.py](../backend/apps/accounts/authorization.py) | 404, so the record's existence is not revealed |

> **Both are required.** A scoped queryset does not authorize creating, updating or deleting. It only says which records the user can reach. A patient can reach their own medical record, but must never edit it.

## Permission matrix

| Operation | Patient | Doctor | Receptionist | Admin |
|---|---|---|---|---|
| Browse active clinics, departments and doctors | Yes | Yes | Yes | Yes |
| View available slots | Yes | Yes | Yes | Yes |
| Book an appointment | Own | No | No | No |
| View appointments | Own | Assigned | Their clinic | All |
| Confirm appointments | No | No | Their clinic | All |
| Cancel and reschedule appointments | Own, subject to rules | No | Their clinic, subject to rules | All, subject to rules |
| Manage availability | No | Own | No | No |
| View queues | Own entry | Own queue | Their clinic | All |
| Check in patients and mark no-shows | No | No | Their clinic | All |
| Manage queues | No | Own queue, permitted transitions | Their clinic, permitted transitions | All, permitted transitions |
| Start and complete consultations | No | Own queue | No | No |
| Create medical records | No | Assigned appointment, during the consultation | No | No |
| View medical records | Own, patient-visible fields, after completion | Own appointments | No | No |
| Update medical records | No | Own appointments, during the consultation | No | No |
| Create, change and delete prescriptions | No | Own appointments, during the consultation | No | No |
| View prescriptions | Own, after completion | Own appointments | No | No |
| Generate, view and review AI summaries | No | Own appointments | No | No |
| View notifications | Own | Own | Own | Own |
| View statistics | No | Own visits | No | All clinics, totals only |

### Appointment fields

| Field | Patient | Doctor | Receptionist | Admin |
|---|---|---|---|---|
| Time, status, doctor, clinic and fee | Yes | Yes | Yes | Yes |
| Patient's name | Not included | Yes | Yes | Yes |
| Patient's phone number | Not included | No | Yes | Yes |
| Visit reason and cancellation reason | Yes | Yes | No | No |

The reasons can contain health details, so operational staff do not receive them, not even a reason they wrote. Each role has its own serializer with an explicit field list.

## Permission classes

`IsPatient`, `IsDoctor`, `IsReceptionist` and `IsAdmin` each allow one role. Combine them with `|`:

```python
permission_classes = [IsDoctor | IsReceptionist]
```

A viewset with different rules for each action can use `ActionPermissionsMixin` with `permissions_by_action`. It adds `IsInUserScope` and refuses any action that is not listed.

`IsInUserScope` checks a single object against the same scoped querysets used for lists. It refuses any type that has no scope. List it separately instead of combining it with `|`. It has no effect on list or create operations.

`IsAuthenticated` remains the default for every view.

## Scoped querysets

| Function | Patient | Doctor | Receptionist | Admin |
|---|---|---|---|---|
| `appointments_for(user)` | Own | Assigned | Their clinic | All |
| `queue_entries_for(user)` | Own | Own queue | Their clinic | All |
| `queue_doctors_for(user)` | None | Self | Their clinic | All |
| `medical_records_for(user)` | Own, after completion | Own appointments | None | None |
| `prescriptions_for(user)` | Own, after completion | Own appointments | None | None |
| `ai_summaries_for(user)` | None | Own appointments | None | None |
| `notifications_for(user)` | Own | Own | Own | Own |
| `managed_slots_for(user)` | None | Own | None | None |

- **Clinic:** a receptionist's clinic is `User.clinic`. An appointment's clinic is found through its slot, doctor and department. Patients are not tied to a clinic.
- **Assignment:** doctors reach records from their own appointments only. Working in the same clinic, or having treated the same patient, gives no extra access.
- **Safe failure:** anonymous and inactive users, unknown roles, and users without the profile or clinic their role needs get an empty queryset.

## WebSocket events

WebSockets only deliver events. Every change still goes through the REST API and its permission checks.

`groups_for(user)` in [groups.py](../backend/apps/realtime/groups.py) chooses a connection's groups from the database user:

| Role | Receives events about |
|---|---|
| Patient | Their own visits, place in the queue and notifications |
| Doctor | Their own visits, queue, AI summaries and notifications |
| Receptionist | Visits in their clinic, and their own notifications |
| Admin | Visits in every clinic, and their own notifications |

- Clients cannot choose a group.
- Events contain only a type, an ID and a time. Never add names, reasons or clinical data.
- A connection closes when the user's role, clinic, password or active status changes.

## Building a new API

A simplified example. The real medical record API also takes locks and checks the status, in `apps/medical_records`:

```python
class MedicalRecordViewSet(
    mixins.CreateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [IsDoctor, IsInUserScope]
    serializer_class = MedicalRecordSerializer

    def get_queryset(self):
        return medical_records_for(self.request.user)


class MedicalRecordSerializer(serializers.ModelSerializer):
    def get_fields(self):
        fields = super().get_fields()
        # Only appointments the doctor can reach are accepted.
        fields["appointment"].queryset = appointments_for(self.context["request"].user)
        # The appointment cannot change after the record is created.
        fields["appointment"].read_only = self.instance is not None
        return fields
```

Every new endpoint must:

1. Set permission classes for each operation. Reading and writing often need different ones.
2. Use a scoped queryset in `get_queryset()`, never `Model.objects.all()`.
3. Validate related objects through the scoped querysets when creating records.
4. Set the owner from `request.user`. Never accept a role, user or clinic from the request as proof of access.
5. Make ownership fields read-only on update: patient, doctor, clinic, slot and appointment.
6. Apply the workflow rules, such as allowed status changes. Being in scope is not enough.
7. Give patients a separate medical record serializer that lists the fields they may see. `medical_records_for()` limits rows, not fields. `PatientMedicalRecordSerializer` is that list, and it must never include clinical notes.

For a write that takes locks, do the scope check inside the service, after locking. The user may have lost access while waiting. `reload_actor()` reads the account again.

Background tasks must do the same. The documentation agent checks the doctor's access when a job starts and again before saving, because the account may have changed while the job waited.

When adding a scoped model, add its function to `SCOPES` so that `IsInUserScope` can use it.

## Preventing privilege escalation

- Public registration always creates a patient. It rejects `role`, `is_staff`, `is_superuser`, `clinic` and any other unexpected field.
- No API changes a role, clinic or staff flag. This is done in Django Admin.
- Inactive users are rejected, even with a valid token.

## Application Admin and Django superuser

| | Application Admin | Django superuser |
|---|---|---|
| Set by | `User.role = ADMIN` | `is_superuser = True` |
| Used for | CareFlow APIs | Django Admin |
| Clinical records | No access through the API | Full access in Django Admin |

Neither one implies the other, and the API ignores `is_staff` and `is_superuser`. Superusers maintain the database directly, so the restrictions above do not apply to them in Django Admin. Give out superuser access sparingly. The administrator created by `seed_initial` has both.

Doctors, receptionists and patients cannot open Django Admin.
