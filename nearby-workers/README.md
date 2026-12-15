# NearBy Workers

A Django web app that connects **clients** (work providers) with skilled **workers** near them — electricians, painters, masons, plumbers and more. Clients search by trade, area and budget and send work requests; workers accept or reject; both sides review each other afterwards; an **admin** moderates everything.

![Home](docs/screenshots/rebuilt/home.png)

## Features

**Workers** — register with trade, area, experience, hourly wage and résumé · edit profile and availability · accept / reject requests · browse open jobs · see reviews

**Clients** — register · search workers by trade, name, area, max wage; sort by rating / wage / experience · send a request (wage is calculated from hours × rate) · mark work completed or cancel · post job listings · review workers

**Admin** — dashboard · view, edit, deactivate or delete workers and clients · review analysis (top-rated workers, all reviews) · read user feedback

**Everyone** — feedback form · ratings and reviews after completed jobs · hashed passwords, CSRF protection, role-based access control

| Worker search | Worker dashboard |
|---|---|
| ![](docs/screenshots/rebuilt/client-find-workers.png) | ![](docs/screenshots/rebuilt/worker-dashboard.png) |

## Run it locally

Requires Python 3.11+.

```bash
git clone <your-repo-url> nearby-workers
cd nearby-workers
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo          # optional: demo accounts + sample data
python manage.py runserver
```

Open <http://127.0.0.1:8000/Workforceweb/> (same URL as the original).

Demo accounts created by `seed_demo` (local development only):

| Role | Username | Password | Page |
|---|---|---|---|
| Admin | `admin` | `admin12345` | `/Workforceweb/admin` |
| Client | `arun` | `demo12345` | `/Workforceweb/client` |
| Worker | `ravi` | `demo12345` | `/Workforceweb/worker` |

Django's raw data admin is at `/django-admin/` (log in as `admin`). To make your own admin: `python manage.py createsuperuser`.

## Tests

```bash
python manage.py test
```

19 tests cover registration, login and role checks, the request → accept → complete → review lifecycle, wage calculation, search filters, admin actions and the production-safety guard. GitHub Actions runs them on every push (`.github/workflows/ci.yml`).

## Using MySQL (as in the original)

```bash
pip install mysqlclient
export DATABASE_URL="mysql://user:password@127.0.0.1:3306/nearby"
python manage.py migrate
```


```

## Ideas for next steps

Distance-based "nearby" search (store coordinates), more categories and payment options (both listed as future enhancements in the original report), email notifications, worker photos, and a REST API.

