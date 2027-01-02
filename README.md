# Checkout Sentinels

A secure online shop for privacy and security gear, built with **Flask** and **MySQL** for
**ST5041CMD The Internet and Web Technologies** (3rd semester).

Customers can register, browse products, add them to a cart and check out. Behind the scenes the
**Sentinel** watches every login and order for signs of attack and raises security alerts that admins
review in the admin panel.

## Features

| Area | What it does |
|------|--------------|
| Accounts | Register, log in, log out. Passwords are hashed and must be strong. |
| Shop | Categories, sorting, search with suggestions, product photos (placeholder when none), related products, add to cart without reloading. |
| Sale events | Homepage with a live countdown, discount labels and an "On sale" filter. Sale prices switch on and off with the sale dates. |
| Cart and checkout | Works before logging in (login is only needed to check out), progress steps, update quantities, remove items, checkout form with validation, stock checked inside a database transaction. |
| My orders | Customers see only their own orders and can cancel pending ones. |
| Information pages | About, Privacy, Security, and a contact form that saves messages. |
| Admin panel | Dashboard with a 7-day order chart, product, category and sale CRUD, coupon codes, contact inbox, order review and status changes, user roles and locking, security alerts, audit log viewer. |
| Sentinel | Blocks brute-force logins, flags very large orders and bursts of orders, logs attempts to open admin pages. |
| My account | Shows the customer's details and the time and IP address of their last two logins. |
| Change password | Asks for the current password first. Wrong guesses count towards the login block. |
| Forgot password | Sends a reset link that works once, for 30 minutes. In this demo the link is printed in the Flask console instead of emailed. |
| Login history | Shows the customer's newest 50 login attempts: time, IP address, and success or wrong password. |
| Delete my account | Asks for the password. Not possible while an order is still waiting to be shipped, or for the only admin. |

## CRUD operations

| Table | Create | Read | Update | Delete |
|-------|--------|------|--------|--------|
| Products (admin) | Add product (with optional image) | Shop and admin list | Edit product, replace or remove image | Delete product (image file deleted too) |
| Categories (admin) | Add category | Homepage, shop filter, admin list | Edit name or description | Delete category (products are kept) |
| Contact messages | Contact page | Admin inbox | Mark as done or new | Delete message |
| Sales (admin) | Add sale with start and end time | Homepage and admin list | Edit name, text or dates | Delete sale |
| Coupons (admin) | Add code with percent or NPR discount, minimum order and expiry | Admin list with active, off or expired | Edit any value, switch on or off | Delete coupon |
| Security alerts (admin) | Sentinel raises them, or admin reports an incident | Alerts list and detail | Change status, severity, notes | Delete alert |
| Orders | Checkout | My orders, admin orders | Admin changes status, customer cancels | Removed with the user |
| Users | Register, `create-admin` command | Admin users list | Admin changes role or locks account | Admin deletes user, customer deletes own account |

## Security features

| Threat | Protection | Where |
|--------|------------|-------|
| Stolen password database | Passwords hashed with Werkzeug (`generate_password_hash`) | `auth.py` |
| Weak passwords | Length, upper, lower, number and symbol required | `validators.py`, `static/js/main.js` |
| Brute-force login | 5 failed attempts in 15 minutes blocks that username and raises a HIGH alert | `sentinel.py` |
| Password spraying (one password tried on many accounts) | Failed logins for 5 different usernames from one IP address in 15 minutes block logins from that address and raise a HIGH alert | `sentinel.py` |
| Bot sign-ups | One IP address can create 5 accounts an hour, then registration is refused (error 429) | `sentinel.py`, `auth.py` |
| Username guessing | Same "Invalid username or password" message for every failure | `auth.py` |
| Stolen or guessed reset links | Random 256-bit token, only its SHA-256 hash is stored, works once and for 30 minutes, 3 links an hour per account, same reply for unknown emails | `password_reset.py`, `auth.py` |
| SQL injection | Every query uses `%s` placeholders | `db.py` and all routes |
| Cross-site scripting (XSS) | Jinja2 auto-escaping, `textContent` in JavaScript, Content Security Policy | templates, `app.py` |
| Cross-site request forgery (CSRF) | Flask-WTF `CSRFProtect` token on every POST form | `app.py`, templates |
| Clickjacking | `X-Frame-Options: DENY` | `app.py` |
| Session hijacking | HttpOnly and SameSite cookies, new session on login, 30 minute expiry with a warning 2 minutes before | `config.py`, `auth.py` |
| Unauthorised access | `login_required` and `admin_required` decorators (role-based access) | `security.py` |
| Reading other people's orders (IDOR) | Orders are only shown to their owner or an admin | `orders.py` |
| Price tampering | Prices always come from the database, never from the form | `orders.py` |
| Surprise price at checkout | If a sale ends while the form is open, the customer sees the new total before the order is placed | `orders.py` |
| Overselling stock | Checkout locks product rows (`SELECT ... FOR UPDATE`) in a transaction | `orders.py` |
| Open redirect | `next` after login must be a path on this site | `security.py` |
| Fraud | Orders over NPR 50,000 or more than 3 orders in 10 minutes are flagged for review | `sentinel.py` |
| Contact form spam | At most 5 messages an hour from one IP address | `pages.py` |
| Malicious file upload | Images only: extension allow-list, real image bytes checked, 2 MB limit, saved under a random name | `uploads.py`, `config.py` |
| Leaking secrets | Secret key and DB password come from `.env`, which is git-ignored | `config.py`, `.gitignore` |
| Leaking error details | Custom error pages, debug mode off | `app.py` |
| Misused browser features, HTTPS downgrade | `Permissions-Policy` turns off camera, microphone, location and payment; HSTS sent over HTTPS | `app.py` |
| Unreported vulnerabilities | `/.well-known/security.txt` says where to report them; `robots.txt` keeps private pages out of search results | `app.py` |
| Misused admin account | Every admin change (products, categories, sales, coupons, alerts, contact messages, order status, user roles, locks, deletes) is saved in `admin_audit_log` with who, what, when and IP, and admins can read it at `/admin/audit` | `audit.py`, `admin.py` |
| Attacks going unnoticed | Logins, sign-ups and alerts written to `logs/security.log` (rotates at 1 MB, keeps 5 files, line breaks escaped so lines can't be forged) | `security_log.py`, `sentinel.py` |

## How to run it

You need Python 3.10+ and MySQL (XAMPP's MySQL/MariaDB works too).

```bash
# 1. Get the code
git clone https://github.com/arunstha00977/Checkout_Sentinals_3rd_Sem.git
cd Checkout_Sentinals_3rd_Sem

# 2. Create a virtual environment and install packages
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux
pip install -r requirements.txt

# 3. Create the database and sample products
mysql -u root -p < schema.sql

# Already have the database from an earlier version? Apply new changes instead:
# mysql -u root -p < migrations/001_add_product_image.sql   (skip any file you have already run)
# mysql -u root -p < migrations/002_add_sales.sql
# mysql -u root -p < migrations/003_add_categories_and_messages.sql
# mysql -u root -p < migrations/004_add_password_spray_alert.sql
# mysql -u root -p < migrations/005_add_registrations.sql
# mysql -u root -p < migrations/006_add_admin_audit_log.sql
# mysql -u root -p < migrations/007_add_password_resets.sql
# mysql -u root -p < migrations/008_add_coupons.sql

# 4. Settings: copy .env.example to .env and fill in your MySQL password and a secret key
copy .env.example .env         # Windows  (cp on macOS / Linux)

# 5. Create an admin account
flask --app app create-admin admin admin@example.com

# 6. Start the app
flask --app app run
```

Open http://127.0.0.1:5000. Register a normal account to shop, and log in as the admin to use the admin panel.

### Try the Sentinel
- Enter a wrong password 5 times for one username: the login gets blocked and a HIGH alert appears.
- Enter a wrong password for 5 different usernames: logins from your address are paused and a HIGH alert appears.
- Place an order over NPR 50,000 (for example 7 encrypted USB drives at the sale price): it is flagged for review.
- Log in as a customer and open `/admin`: you get "Access denied" and a LOW alert is logged.

### Run the tests
The tests use **pytest** and their own database, `checkout_sentinels_test`, which is deleted and built
again from `schema.sql` before every test. Your real `checkout_sentinels` data is never touched.
The tests log in to MySQL with the same `DB_USER` and `DB_PASSWORD` from your `.env`.

```bash
python -m pytest            # run every test
python -m pytest -v         # show each test name
```

To use a different name for the test database, set `TEST_DB_NAME` in `.env`.

## Project structure

```
app.py            Flask app, security headers, error pages
config.py         Settings and Sentinel limits (reads .env)
db.py             MySQL connection, query helpers, create-admin command
security.py       login_required, admin_required, safe redirects
sentinel.py       Security monitor: login and order checks, alerts
validators.py     Server-side input validation
auth.py           Register, login, logout, forgotten password pages
password_reset.py Password reset links: create, check, use once
account.py        My account page, login history, change password, delete account
shop.py           Product list and details
pages.py          About, privacy, security and contact pages
sale.py           Which sale is running, sale prices, countdown
orders.py         Cart, checkout, my orders
admin.py          Admin panel: products, categories, sales, coupons, orders, users, alerts, messages, audit log
uploads.py        Safe product image uploads (type, size and random file name checks)
schema.sql        Database tables and sample products
migrations/       SQL changes for databases created with an older schema.sql
tests/            pytest tests; conftest.py builds the test database and the test client
templates/        Jinja2 HTML templates
static/css/       Responsive stylesheet: design tokens (colours, spacing scale), layout grid, buttons
static/fonts/     Self-hosted Archivo web font (SIL OFL licence), so the CSP stays self-only
static/js/        Form validation, confirmations, mobile menu, sale countdown, cart with fetch, search suggestions
static/img/       Homepage picture, sample product pictures, placeholder, icon
static/uploads/   Uploaded product images (git-ignored)
```

## Topics from the module used here

HTML forms, semantic HTML, tables and lists, CSS box model, flexbox, styling forms, responsive design,
JavaScript DOM manipulation, form validation, events, array methods, destructuring, Flask routing,
Jinja2 templates, static files, HTTP methods, form handling, flash messages, redirects, error handling,
MySQL CRUD, sessions, user registration, login, password hashing, protected routes, CSRF protection,
role-based access, admin panel and input validation.
