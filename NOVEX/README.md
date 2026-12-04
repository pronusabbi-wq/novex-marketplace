# NOVEX — Next-generation marketplace starter

A responsive Flask + SQLite e-commerce starter with a liquid-glass-inspired interface.

## Run on Windows

1. Install Python 3.10+.
2. Extract this folder.
3. Open Command Prompt in the `NOVEX` folder.
4. Run each command separately:

```bat
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements.txt
py app.py
```

5. Open `http://127.0.0.1:5000`.

Keep the terminal open while using the site.

## Admin account (development only)

- Email: `admin@novex.local`
- Password: `ChangeMe123!`

Change these before the first run by setting environment variables:

```bat
set NOVEX_ADMIN_EMAIL=your-admin@example.com
set NOVEX_ADMIN_PASSWORD=use-a-strong-unique-password
set NOVEX_SECRET_KEY=replace-with-a-long-random-secret
py app.py
```

The admin is seeded only when the database has no admin account. If you already launched once, the default admin may already exist in `novex.db`.

## Mobile on the same Wi-Fi

The server binds to `0.0.0.0`, so on your PC run `ipconfig`, find the active adapter's IPv4 address, then open `http://YOUR-PC-IP:5000` on a phone connected to the same Wi-Fi. Allow Python through Windows Firewall on private networks if prompted.

## Included in this starter

- Customer registration/login with hashed passwords
- Customer profile name update
- Product catalog, search and category filtering
- Product details, sizes, colors, weight, stock and descriptions
- Session shopping bag and checkout order creation
- COD and payment-method selection recorded as pending
- Wishlist and product reviews
- Customer order history
- Admin dashboard, product create/edit/hide and order status management
- Basic seller workspace and product management
- Responsive mobile bottom navigation and liquid-glass visual styling

## Important production gaps

This is a working local starter, not a finished commercial marketplace. Before public launch, add CSRF protection, rate limiting, email verification and password-reset tokens, secure cookie settings, database migrations/backups, image upload validation/storage, seller identity verification, audit logs, shipping integrations, and tests.

Payment options other than COD are **not integrated**. No payment is marked successful. For bKash, Nagad, Rocket, cards or SSLCommerz, obtain merchant credentials and implement the provider's official sandbox/production API, signed callback verification, idempotency and reconciliation. Never collect or store raw card details.

The AI assistant, AI recommendations, chat, real-time notifications, advanced analytics, coupons, product comparisons, refunds and live courier tracking are not yet implemented. Add them as separate modules with real service integrations; do not present placeholder interactions as live services.

For public hosting, use a production WSGI server (e.g. Waitress on Windows or Gunicorn on Linux), HTTPS, a production database and a managed host. Do not expose Flask's development server directly to the internet.


## Put NOVEX online for phones anywhere (public internet)

The local address `127.0.0.1:5000` works only on the computer running the app.
To let customers open NOVEX from any phone, on mobile data or any Wi-Fi, deploy it
to a public hosting service and share its HTTPS URL.

### Deploy with Render

1. Create a GitHub account and a new **private** repository named `novex-marketplace`.
2. Extract this ZIP and upload the contents of the `NOVEX` folder to that repository.
3. Create a Render account at https://render.com and connect GitHub.
4. In Render choose **New + → Blueprint**, select your repository, and let Render
   read `render.yaml`.
5. When prompted, enter `NOVEX_ADMIN_EMAIL` and a strong unique
   `NOVEX_ADMIN_PASSWORD`. Do not use the sample development password.
6. Deploy. Render will provide a public HTTPS address such as
   `https://novex-marketplace.onrender.com`.
7. Open that URL from any phone or computer. No shared Wi-Fi is required.
8. For a custom domain, add your domain in the Render service settings and follow
   Render's DNS instructions.

### Important hosting and production notes

- This deployment blueprint uses a persistent disk for the SQLite database.
  A persistent disk requires a paid Render web-service plan. Without persistent
  storage, orders and customer accounts can be lost on redeploy/restart.
- Keep the GitHub repository private. Never commit passwords, API keys, or payment
  gateway secrets.
- The app is a starter. Before accepting real customers/payments, add CSRF protection,
  rate limiting, email verification/password reset, production backups, privacy and
  refund policies, and test authorization thoroughly.
- bKash, Nagad, Rocket and card options currently create orders with payment pending;
  they are not connected to live payment gateways. Configure official merchant
  accounts and sandbox credentials before enabling real online payments.
- A public deployment is not the same as a mobile app-store app. Customers use the
  website in their phone browser; a PWA/installable app can be added as a later step.
