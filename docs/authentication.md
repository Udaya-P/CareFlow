# Authentication

The API uses JSON Web Tokens (JWT). All four roles log in through the same endpoint. Only patients can register themselves. Django Admin keeps its own session login.

| Method | Endpoint | Send | Purpose |
|---|---|---|---|
| POST | `/api/auth/register/` | Account details | Create a patient account |
| POST | `/api/auth/login/` | Username and password | Get an access and a refresh token |
| POST | `/api/auth/token/refresh/` | Refresh token | Get a new token pair |
| POST | `/api/auth/logout/` | Refresh token | Revoke that refresh token |
| GET | `/api/auth/me/` | Access token | Get the current user and profile |
| POST | `/api/auth/change-password/` | Access token and passwords | Change the password |

Send the access token in a header: `Authorization: Bearer <access-token>`.

In Swagger, call the login endpoint, copy the `access` value, select **Authorize** and paste it without the word `Bearer`.

## Token lifecycle

| Token | Lifetime | Use |
|---|---|---|
| Access | 15 minutes | Sent with every request |
| Refresh | 7 days | Exchanged for a new pair |

- **Refresh:** each refresh token works once. Store the new one from every response.
- **Logout:** revokes the refresh token. An access token already issued keeps working until it expires. If you send an access token with the logout request, it must be valid and belong to the same user.
- **Password change:** every existing access and refresh token stops working at once, including when the password is changed in Django Admin. The user must log in again.
- **Deactivation:** inactive users cannot log in, and their tokens are rejected.

The user's role is not stored in the token. It is always read from the database.

## Token tables

Simple JWT's migrations add two tables. `OutstandingToken` records each refresh token and its user. `BlacklistedToken` marks the ones that are revoked. Remove expired rows from time to time:

```bash
python manage.py flushexpiredtokens
```

## Security limitations

- Refresh token rotation does not detect stolen token families. If a used token is sent again it is rejected, but newer tokens from the same login stay valid.
- Request limits are counted in each server process's memory and reset on restart. They are not complete protection against password guessing.
- Email addresses are checked for duplicates without regard to case, but the database does not enforce it. Two registrations at the same moment could share an email address.
- Registration tells the caller whether a username or email address is taken.
- `OutstandingToken` stores refresh tokens as text. Django Admin hides them, but anyone who can read the database can see them.
- There is no email verification or password reset yet.
