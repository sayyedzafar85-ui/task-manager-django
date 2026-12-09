# Task Manager

Take-home assignment: a small task and project management system with a Laravel API, a Django service and a React frontend. All three share one MySQL database (TiDB Cloud) and one login.

- Laravel API (auth, projects, tasks, users): https://github.com/sayyedzafar85-ui/task-manager-laravel
- Django service (task status and overdue logic): https://github.com/sayyedzafar85-ui/task-manager-django
- React frontend: https://github.com/sayyedzafar85-ui/task-manager-react

The README is the same in all three repos.

## Live demo

- App: https://task-manager-react-blue-nine.vercel.app
- Laravel API: https://task-manager-laravel-five.vercel.app/api (lists the endpoints, health check at `/up`)
- Django API: https://task-manager-django-jet.vercel.app/api (lists the endpoints, health check at `/api/health`)

Login details:

```
Admin   admin@taskmanager.test  / Admin@12345
Admin   daniel@taskmanager.test / Admin@12345
User    john@taskmanager.test   / User@12345
User    sara@taskmanager.test   / User@12345
```

The other seeded users (ahmed, emily, luca and priya, all @taskmanager.test) use `User@12345` as well. The login page also has Admin / User buttons that fill in the admin and John.

There's enough data to click around: 8 people (2 admins, 6 users), 6 projects and 31 tasks in every status, including two that an admin already closed. Due dates are relative to the day I seeded, so four open tasks were already late and show up as Overdue.

Quickest way to see the overdue flow: log in as admin and open "Website Redesign". One of its tasks is past the due date, so it shows as Overdue and the admin gets a Close button. Log in as John and the same task is locked. Creating a task with a past due date also works if you want to try it yourself.

## How it's split

The brief asked for both Laravel and Django, so I gave each one its own job instead of building the same features twice:

- **Laravel** handles auth (register/login with Sanctum tokens), roles, projects, creating and assigning tasks, users and profile. It owns the schema through its migrations.
- **Django** only deals with task status. It marks past-due tasks as OVERDUE, checks every status change and lets admins close overdue tasks.
- **React** talks to both.

Django has no users or login of its own. Its models point at Laravel's tables (`managed = False`), and it checks the Sanctum token directly against `personal_access_tokens` (sha256 of the token part, plus `expires_at`). So one login works on both APIs, and logging out kills the token everywhere.

Laravel never touches `status`. New tasks always start as TODO and OVERDUE/CLOSED tasks can't be edited there, so all the status rules sit in one place.

## Task status rules

```
TODO <-> IN_PROGRESS <-> DONE      assignee or admin
TODO / IN_PROGRESS -> OVERDUE      automatic, once due_date < today
OVERDUE -> CLOSED                  admin only
```

- An OVERDUE task can't go back to IN_PROGRESS (or anything else). Only an admin can close it.
- DONE can be reopened, but not after the due date.
- A task due today isn't overdue yet. Dates are compared in UTC.

Tasks get marked overdue in three places:

1. A daily Vercel cron (`/api/cron/mark-overdue`, needs `CRON_SECRET`). Locally there's `python manage.py mark_overdue`.
2. Right before any status change or close, so the rules hold even if the cron hasn't run yet. The row is locked with `select_for_update` while it's checked.
3. When the frontend loads a task list it calls `POST /api/overdue/sync`. Vercel's free plan only runs crons once a day, so this keeps things accurate in between.

The sweep itself is a single UPDATE that uses the `(status, due_date)` index.

## Roles

**Admin** can create, edit and delete projects, create and assign tasks, see everything, close overdue tasks (one at a time or all in a project) and add users or other admins.

**User** only sees their own tasks (and the projects that have them), moves their tasks between To Do / In Progress / Done, and can update their profile and password. Registering always creates a normal user.

## API

Both APIs take `Authorization: Bearer <token>` and answer with `{ success, message, data }`, or `{ success: false, message, errors }` on errors.

Laravel (`/api`):

```
POST   /auth/register              public
POST   /auth/login                 public
GET    /auth/me
POST   /auth/logout
PUT    /profile                    name, email
PUT    /profile/password           current_password, password, password_confirmation

GET    /projects                   admin: all, user: projects with their tasks
GET    /projects/{id}
POST   /projects                   admin
PUT    /projects/{id}              admin
DELETE /projects/{id}              admin

GET    /tasks                      filters: status, priority, project_id, assigned_to, search, per_page
GET    /tasks/{id}
POST   /tasks                      admin
PUT    /tasks/{id}                 admin, not for OVERDUE / CLOSED tasks
DELETE /tasks/{id}                 admin

GET    /users                      admin
POST   /users                      admin, role USER or ADMIN
```

Django (`/api`):

```
PATCH  /tasks/{id}/status          assignee or admin, {"status": "DONE"}
POST   /tasks/{id}/close           admin, overdue tasks only
POST   /tasks/close-overdue        admin, optional {"project_id": 1}
GET    /tasks/overdue              admin
POST   /overdue/sync               any signed-in user
GET    /cron/mark-overdue          Vercel cron (Bearer CRON_SECRET)
GET    /health
```

## Security

- bcrypt passwords (min 8 chars with letters and numbers), tokens expire after 7 days
- rate limits on login (5/min per email + IP), register and password change; Django allows 120 requests/min per user
- role checks on admin routes, plus policies so a user can't read or change someone else's task
- `role` isn't mass assignable, so you can't make yourself admin through register or the profile form
- changing the password needs the current one and signs out other devices
- validation on every write (form requests in Laravel, serializers in Django), and the search input is escaped before it goes into `LIKE`
- CORS only allows the frontend URL, security headers on every response (nosniff, frame deny, no-referrer, HSTS), debug off in production
- TLS to the database, and all secrets live in Vercel env vars, not in the repos

## Running it locally

You'll need PHP 8.2+ with Composer, Python 3.12+, Node 20+, and MySQL 8 or TiDB. Both backends have to point at the same database.

Laravel:

```bash
cd task-manager-laravel
composer install
cp .env.example .env
php artisan key:generate
# fill in DB_* (for TiDB also MYSQL_ATTR_SSL_CA)
php artisan migrate --seed
php artisan serve                   # localhost:8000
```

Django:

```bash
cd task-manager-django
python -m venv .venv
.venv\Scripts\activate              # or: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env                # same DB_* as Laravel, DB_SSL=true for TiDB
python manage.py runserver 8001
```

React:

```bash
cd task-manager-react
npm install
cp .env.example .env                # the two API URLs
npm run dev                         # localhost:5173
```

If you don't want to set up MySQL, SQLite works too: `DB_CONNECTION=sqlite` in Laravel, and in Django `DB_CONNECTION=sqlite` with `DB_DATABASE` set to the full path of Laravel's `database/database.sqlite`.

`APP_TIMEZONE` has to match in both backends (UTC by default). The other env vars are listed in each `.env.example`.

## Tests

```bash
php artisan test              # Laravel, 42 tests
python manage.py test         # Django, 26 tests
npm run lint                  # React
```

Both test suites run on in-memory SQLite. Code style is checked with Pint (Laravel), Ruff (Django) and ESLint + Prettier (React).

## Deployment

All three are on Vercel and the database is a TiDB Cloud cluster in Singapore. I ran the migrations and seeder against TiDB from my machine.

A few things I ran into:

- Laravel runs on the community `vercel-php` runtime. `api/index.php` resets `SCRIPT_NAME` before loading `public/index.php`, otherwise Laravel strips `/api` from every route and everything returns 404.
- Django runs on `@vercel/python`. The Ruff config is in `ruff.toml` on purpose: when there's a `pyproject.toml`, Vercel installs dependencies from it instead of `requirements.txt`.
- Both backends are pinned to the `sin1` region. On the default US region every query went to Singapore and back, and requests took 3-5 seconds.

DB credentials, `APP_KEY`, `DJANGO_SECRET_KEY`, `CRON_SECRET`, the CORS origins and the React API URLs are all set as Vercel environment variables.

## What I'd add with more time

- more user management (change a user's role, deactivate accounts)
- Redis for the Django throttle, right now it's per serverless instance
- an email when a task goes overdue
- frontend tests
