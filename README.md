# Mess Ordering

A beginner-friendly college mess food-ordering app built with Python 3, Flask, SQLite, HTML, CSS, and vanilla JavaScript. Students can browse a categorized menu, build a cart, place an order for pickup, get a token, and follow its status. Staff have a protected order dashboard and menu manager.

## Pages

- **Today’s menu** — Breakfast, Lunch, Snacks, and Dinner; availability, prices, descriptions, and optional images.
- **Register / Log in** — student registration and shared role-based login.
- **Cart / Checkout** — quantity changes, server-calculated total, pickup time, and “Place order — pay at mess counter”.
- **My orders / Order details** — history, token, status, line items, and cancellation while the order is still Received.
- **Staff order desk** — active orders, next status update, and today’s active order count/value.
- **Menu manager** — add/edit, hide/show, and mark dishes available/unavailable.

## Run on Windows

Open PowerShell in this project folder:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python app.py
```

If PowerShell blocks activation, you can run the environment Python directly: `.venv\Scripts\python.exe -m pip install -r requirements.txt`, then `.venv\Scripts\python.exe app.py`.

## Run on macOS / Linux

Open Terminal in this project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

Then visit <http://127.0.0.1:5000> in a browser. The SQLite database is created automatically on first run, and sample dishes are inserted if the menu is empty. If port 5000 is already in use, set `$env:PORT = "5001"` in PowerShell before `python app.py`, then open <http://127.0.0.1:5001>.

## Demo staff account

- **Email:** `admin@mess.local`
- **Password:** `ChangeMe123!`

Choose **Log in** on the shared login page. Registration only creates student accounts. For a local demo, this account is ready immediately. Before real deployment, set `MESS_ADMIN_PASSWORD` to a strong password and `MESS_ADMIN_EMAIL` to the staff email before the database is first created; use a new/empty database so the demo row is not already present. The app never stores a plain-text password; it stores a Werkzeug password hash.

## Configuration and deployment notes

`app.py` uses safe local defaults for a quick demo. For any shared or public deployment, set a long random `SECRET_KEY` and a private `DATABASE_PATH` in the environment. `.env.example` lists the setting names; Flask does not load `.env` automatically, so export/set the values in your terminal or hosting configuration.

Example PowerShell session settings:

```powershell
$env:SECRET_KEY = "paste-a-long-random-secret-here"
$env:MESS_ADMIN_PASSWORD = "use-a-new-strong-password"
python app.py
```

Example macOS/Linux session settings:

```bash
export SECRET_KEY='paste-a-long-random-secret-here'
export MESS_ADMIN_PASSWORD='use-a-new-strong-password'
python app.py
```

Use a production WSGI server and turn off debug mode when deploying. No online payment processing is included. Prices and totals are checked/calculated by the server. Menu image links are optional external HTTP(S) URLs.

## Photography and design

The menu and hero use real food photography hosted by Unsplash, with photo credits and original photo pages listed in `static/images/PHOTO_CREDITS.md`. The browser loads these images from the internet. For an offline or production deployment, replace each image URL through the staff menu editor with images that you host and are licensed to use.

## Deploy a public demo on Render

This repo includes `render.yaml` for a one-click Render Blueprint setup. First push this project to a GitHub repository, then in Render choose **New → Blueprint** and select that repository. Render will ask you to enter `MESS_ADMIN_PASSWORD`; choose a private password with at least 12 characters. The app generates a private `SECRET_KEY` automatically and refuses to start in production with the demo password. After the first deploy finishes, Render shows the public `onrender.com` link.

This Blueprint uses Render's free web service with SQLite at `/tmp/mess_ordering.db`. Free services can sleep while idle and their filesystem is temporary, so demo orders and menu edits can disappear after a restart or deploy. Use a persistent database such as PostgreSQL for real users or data that must last. Free Render services can also take about a minute to wake after idle time.

## Simple implementation choices

- SQLite and Python’s built-in `sqlite3` module keep the database easy to inspect and require no separate database server.
- Pickup time is stored as the time text selected by the student; this starter does not define mess opening hours or validate a time window.
- The dashboard’s “active order value” and count include orders placed today that are not Completed; completed orders stay in the student’s history.
- Cancelling an order still in Received changes it to Completed so no extra status is needed in the requested workflow. The order remains in history.
- Staff can only move an order forward one step at a time: Received → Preparing → Ready → Completed.
- Tokens are short random six-character hexadecimal strings and are checked for uniqueness before saving.

## Project structure

```text
app.py
requirements.txt
.env.example
README.md
templates/
  base.html, menu.html, register.html, login.html, cart.html, checkout.html
  orders.html, order_detail.html, staff_dashboard.html, staff_menu.html, error.html
static/
  css/style.css
  js/app.js
  images/   (reserved for local image assets; demo uses CSS artwork)
```

