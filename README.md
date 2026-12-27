# project-relay
Project Management Platform designed for MSPs providing project and support to schools

**Live demo site:** https://project-relay-o1gy.onrender.com

## Roles
| Role | Can |
|---|---|
| Administrator | Manage users, import GIAS data and everything a project manager can do |
| Project Manager | Create and edit projects, milestones and tasks. |
| Technician | View projects and complete tasks they are assigned to |

## Running Locally

### Requirements
- Python 3.12 or later
- PostgreSQL database

### Setup
1. Clone the repo and create a virtual enviroment:

   ```
   git clone https://github.com/daniela-tio/project-relay.git
   cd project-relay
   python -m venv .venv
   Linux: .venv/bin/activate    Windows: .venv/Scripts/activate
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and fill in the values:

   | Variable | Purpose | Example |
   |---|---|---|
   | `SECRET_KEY` | Django secret key | any long random string of characters |
   | `DEBUG` | Show detailed errors | `True` |
   | `ALLOWED_HOSTS` | Hosts the app will respond to | `localhost,127.0.0.1` |
   | `DATABASE_URL` | PostgreSQL connection string | `postgres://user:password@localhost:5432/project_relay` |
   | `CSRF_TRUSTED_ORIGINS` | Trusted origins for form posts used on production environments only | leave blank |
   | `SECURE_SSL_REDIRECT` | Redirect HTTP to HTTPS used on production environments only | `True` |
   | `ADMIN_ENABLED` | Enable Django's built-in admin at `/admin/` | `False` |

3. Create the database tables and an administrator account:

   ```
   python manage.py migrate
   python manage.py createsuperuser
   ```

4. Start the development server and sign in at http://127.0.0.1:8000:

   ```
   python manage.py runserver
   ```




















   
