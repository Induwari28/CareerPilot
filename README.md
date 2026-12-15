# CareerPilot — Internship Application and Career Preparation Platform
#### Video Demo: [https://youtu.be/2qZOsOrtPdI]
#### Description:

## Project overview

CareerPilot is a web-based internship application and career preparation platform designed for university students and other early-career job seekers. Applying for several internships at the same time can make it difficult to remember company details, application deadlines, interview dates and preparation responsibilities. CareerPilot brings these activities into one organized workspace, helping users monitor their opportunities and prepare for recruitment stages without relying on scattered notes or separate spreadsheets.

The application uses Python and Flask on the backend, SQLite for persistent relational data, and HTML, Jinja2, CSS and JavaScript on the frontend. It runs locally or in a CS50 Codespace and does not require a paid API or an external database service.

## Features and workflow

Users can register with a name, email address and password, sign in and access a personalized dashboard. Registration checks the email format, password length, password confirmation and duplicate email addresses. Passwords are stored as hashes rather than plaintext. Each user has a separate workspace containing their own applications, interviews and preparation tasks.

The application management module allows users to create, view, edit and delete internship records. Each record contains a company, position, status, optional application date, deadline, job posting URL and notes. Six statuses describe different recruitment stages: Saved, Applied, Under Review, Interview, Offer and Rejected. Users can search by company or position and filter by status. These features make it easier to manage multiple opportunities as their recruitment status changes.

The dashboard summarizes total opportunities, pending applications, upcoming interviews and offers. It displays status counts with native HTML progress bars, recent applications, preparation progress and saved opportunities whose deadlines fall within the next fourteen days. The offer rate divides offers by submitted applications, excluding saved opportunities. When there are no submitted applications, the dashboard displays zero instead of dividing by zero.

The interview module allows a user to schedule, edit and remove interviews linked to an existing application. Interview records include a date and time, interview type and notes. The preparation module provides a checklist for technical practice, behavioral questions, company research, resume preparation and general tasks. Tasks can be marked complete or incomplete and removed. The dashboard reflects the completion count.

## Database design

The relational database contains four tables: `users`, `applications`, `interviews` and `preparation_tasks`. A user can have multiple applications and preparation tasks, while each application can have multiple interview records. Foreign keys establish these relationships, and cascade deletion removes associated interview records when an application is deleted. Indexes support queries by account, application status and interview relationship. A unique constraint prevents duplicate user email addresses.

## Source files and organization

- `app.py` contains Flask routes, database connection management, input validation, authentication, dashboard calculations, application CRUD operations, interview scheduling, checklist operations and error handling. It also provides the `init-db` command.
- `helpers.py` contains the `login_required` decorator, which protects routes from unauthenticated access.
- `schema.sql` defines the database tables, indexes, relationships and constraints. The generated `careerpilot.db` stores application data.
- `templates/layout.html` provides shared navigation, page structure and feedback messages. `templates/macros.html` defines reusable form security fields, status labels and deletion buttons.
- `templates/register.html` and `templates/login.html` provide authentication forms. `templates/index.html` presents the personalized dashboard.
- `templates/applications.html` displays application records and filters. `templates/application_form.html` serves both the creation and editing workflows.
- `templates/interviews.html`, `templates/interview_edit.html` and `templates/interview_fields.html` provide the interview management interface and shared form fields.
- `templates/preparation.html` displays the checklist, while `templates/error.html` provides feedback for supported HTTP errors.
- `static/css/style.css` defines the responsive interface and visual styling. `static/js/script.js` requests confirmation before destructive form submissions.
- `requirements.txt` lists the Flask dependency. `test_app.py` contains automated integration tests. `.gitignore` excludes local development artifacts, and `START_HERE.md` contains reference setup instructions.

## Design decisions and security

The reference implementation uses SQLite because the project has a compact data model and can run without a separate database server. Server-rendered Jinja templates and local CSS avoid the complexity of a separate frontend framework. A shared application form reduces duplication between creation and editing, and native progress bars display statistics without an external chart library.

Database operations use parameterized SQL. Protected routes check authentication, and record queries enforce account ownership. State-changing forms require CSRF tokens, while a Flask secret key protects the signed session cookie. The default timezone is Asia/Colombo, configurable through `CAREERPILOT_TZ`. These measures support a local educational application but do not establish production-level security.

## Running and testing

```bash
python -m pip install -r requirements.txt
export SECRET_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
flask --app app init-db
flask --app app run
```

Open the forwarded port 5000 in the Codespace. Automated tests can be executed using `python -m unittest -v test_app`. In two runs in the CS50 Codespace, all four integration tests passed. These tests cover account isolation, application CRUD and validation, authentication and CSRF, interviews, preparation tasks and cascade deletion. The tests use temporary databases rather than modifying existing user records.

## Personal contributions and AI acknowledgment

[REPLACE THIS PARAGRAPH: Explain why you personally chose CareerPilot, the substantial features or improvements you designed and implemented yourself, the files you modified, the alternatives you considered, and the results of your manual testing. Be specific and truthful. The automated tests above do not demonstrate independent authorship.]

ChatGPT assisted with project planning, database design, the integrated reference implementation, templates, styling, tests and this documentation draft. AI assistance is acknowledged in the relevant source comments. This acknowledgment must remain accurate, and the final project must reflect substantial original work by the student rather than an unchanged AI-generated application.

## Limitations and future improvements

CareerPilot is currently a local educational web application. Potential future improvements include email reminders, password recovery, application follow-up tracking and multi-timezone scheduling. These are possible extensions, not implemented features of the current reference. The project provides a foundation for organizing an internship search and connecting application management with practical interview preparation.
