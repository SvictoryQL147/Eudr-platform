# Start here: run Ala Trace on your computer

This folder has two parts that run together:

- `eudr_core/`: the backend (FastAPI + Postgres/PostGIS), port 8000
- `eudr_web/`: the web app (Next.js), port 3000. In development it passes `/api/*` calls to the backend for you, so open only http://localhost:3000.

You need Python 3.11+, Node.js 20+, and Postgres 16 with PostGIS.

## 1. Backend (PowerShell window 1)

```powershell
cd C:\Users\User\Downloads\eudr_core_service_2\eudr_core
python -m venv venv                                   # skip if venv already exists
.\venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

In `.env` (copy from `.env.example` if you don't have one) set at least:

- `EUDR_DATABASE_URL`: your Postgres password
- `EUDR_JWT_SECRET`: a long random string
- Deforestation screening: `EUDR_SCREENING_PROVIDER=whisp` plus `EUDR_WHISP_API_KEY=...`, or `demo` for labelled fake results

Then update the database. **Run this after every update** (it replaces running SQL files in pgAdmin; it knows what your database already has):

```powershell
.\venv\Scripts\python.exe -m scripts.migrate
.\venv\Scripts\python.exe -m scripts.seed_demo        # optional demo company
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

http://127.0.0.1:8000/health/ready should show `"database":"ok"`.

## 2. Web app (PowerShell window 2)

```powershell
cd C:\Users\User\Downloads\eudr_core_service_2\eudr_web
npm.cmd install
npm.cmd run dev
```

Open http://localhost:3000 and sign in (`demo@eudr.ng` / `demo-password-2026`), or create a company.

Remove `NEXT_PUBLIC_API_URL` from `eudr_web/.env.local` if you set it before. It must stay empty now, because sessions use a secure cookie that only works on the same address.

## 3. What's new in this update (Phase 1)

- **Sign-in security**: sessions are in an httpOnly cookie (scripts on the page can't read it). After 5 wrong passwords an account locks for 15 minutes. Changing a password signs out every other device.
- **Forgot password and invitations**: Team → Invite member emails a link to set a password. Until email is set up (below), the app shows the link so you can send it yourself, for example on WhatsApp. On your computer, emails are printed in the backend window.
- **Roles that really apply**: admin, staff, compliance reviewer and field agent. The server refuses actions a role can't do, and the app hides those buttons.
- **Activity log**: every create, change, sign-in and readiness check is recorded with who and when. The database refuses to edit or delete entries. See it under Activity, and the History card on each farmer, farm and shipment.
- **Permanent document storage** on Cloudflare R2 or AWS S3 (needed on Vercel).
- **Your account** page: change password, sign out everywhere.
- **Automatic checks on GitHub**: every push runs the 109 backend tests plus the web typecheck and build (`.github/workflows/ci.yml`).

## 4. Going live on Vercel: new settings

In Vercel → Project → Settings → Environment Variables, add:

| Variable | Value |
| --- | --- |
| `EUDR_APP_URL` | `https://your-domain` (links in emails point here; it also switches on secure cookies) |
| `EUDR_ENVIRONMENT` | `production` |
| `EUDR_EMAIL_BACKEND` | `resend` |
| `EUDR_RESEND_API_KEY` | from resend.com → API Keys |
| `EUDR_EMAIL_FROM` | `Ala Trace <no-reply@your-domain>` (verify the domain in Resend first) |
| `EUDR_STORAGE_BACKEND` | `s3` |
| `EUDR_S3_BUCKET` | your R2 bucket name, e.g. `ala-trace-documents` |
| `EUDR_S3_ENDPOINT_URL` | `https://<account_id>.r2.cloudflarestorage.com` |
| `EUDR_S3_REGION` | `auto` |
| `EUDR_S3_ACCESS_KEY_ID` / `EUDR_S3_SECRET_ACCESS_KEY` | from R2 → Manage API tokens (Object Read & Write, this bucket only) |
| `EUDR_MAX_UPLOAD_MB` | `4` (Vercel's request size limit) |
| `EUDR_SENTRY_DSN` | optional, from sentry.io → Project → Client Keys |
| `EUDR_JWT_SECRET` | a long random string (40+ characters). **Required**: with `EUDR_ENVIRONMENT=production` the backend refuses to start without it |
| `EUDR_SCREENING_PROVIDER` | `whisp` (with `EUDR_WHISP_API_KEY`) |
| `EUDR_SCREENING_RUN_INLINE` | `true` (Vercel stops work that runs after the response, so screening must run inside the request) |
| `EUDR_WHISP_TIMEOUT_SECONDS` | `250` (must stay below the 300-second function limit in vercel.json) |
| `EUDR_PUBLIC_API_DOCS` | leave unset. In production `/docs` is hidden; set `true` only if you want the API docs public |
| `NEXT_PUBLIC_APP_NAME` | `Ala Trace` |
| `EUDR_GOOGLE_CLIENT_ID` and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` | the same Google OAuth Web client ID, for "Continue with Google" (see below). Leave both unset to hide the button |

Remove `EUDR_STORAGE_DIR` and any `NEXT_PUBLIC_API_URL`.

Optional, once CAC registration is done (shown on the privacy policy and terms pages):

| Variable | Value |
| --- | --- |
| `NEXT_PUBLIC_COMPANY_NAME` | e.g. `Ala Trace Ltd` |
| `NEXT_PUBLIC_COMPANY_RC` | your RC number |
| `NEXT_PUBLIC_COMPANY_ADDRESS` | registered office address |
| `NEXT_PUBLIC_CONTACT_EMAIL` | the inbox customers and farmers can write to |

### Continue with Google

1. Go to console.cloud.google.com, create a project (e.g. "Ala Trace"), then **APIs & Services → OAuth consent screen**: choose External, app name Ala Trace, your support email, and add links to your privacy policy and terms.
2. **APIs & Services → Credentials → Create credentials → OAuth client ID → Web application.**
3. Under **Authorised JavaScript origins** add `https://alatrace.app` and `http://localhost:3000`. No redirect URI is needed.
4. Copy the client ID (it ends in `.apps.googleusercontent.com`) into both variables above on Vercel, and into `eudr_core/.env` (`EUDR_GOOGLE_CLIENT_ID=`) and `eudr_web/.env.local` (`NEXT_PUBLIC_GOOGLE_CLIENT_ID=`) for local testing. Redeploy so the web app picks it up.
5. Publish the consent screen (move it from Testing to In production) so anyone can sign in, not only test users.

The client ID is not a secret. There is no client secret to store: the API checks each Google token's signature with Google's public keys.

Then update the Neon database **from your laptop** (point it at Neon's unpooled URL for this one command):

```powershell
$env:EUDR_DATABASE_URL="postgresql://...neon...?sslmode=require"   # DATABASE_URL_UNPOOLED from Vercel
.\venv\Scripts\python.exe -m scripts.migrate
Remove-Item Env:EUDR_DATABASE_URL
```

For uptime alerts, point a free monitor (Better Stack or UptimeRobot) at `https://your-domain/health/ready`.

## 5. The full flow

Farmers → Register farmer → Add farm (draw the boundary) → **Screen this plot** →
Harvest and Collection → Batches → Create batch → Shipments → New shipment →
Check readiness → fix what it lists → Re-check → Evidence pack.

## Backups (EUDR: keep records for 5 years)

The app never deletes traceability records, and declarations can't be changed or deleted, even in the database. But a database can still be lost, and Neon's own restore window is short: 6 hours on the Free plan, up to 7 days on Launch, up to 30 days on Scale. So keep your own copies too.

Once a month (and before any big change), from the `eudr_core` folder on a computer with PostgreSQL installed:

```powershell
pg_dump "<Neon unpooled connection string>" -Fc -f "alatrace-backup-$(Get-Date -Format yyyy-MM-dd).dump"
```

Store each file somewhere other than Neon, such as your R2/S3 bucket or Google Drive, and keep them for at least 5 years. To check one restores: `pg_restore -l <file>` lists what's inside.

## Declaring a shipment

1. Check readiness until nothing critical is open. A compliance reviewer or admin can waive a finding that doesn't apply, with a written reason; the deforestation and mapping checks can't be waived.
2. **Production plots** shows whether the plot file passes the EU Information System's GeoJSON rules (closed shapes, no holes or crossings, 6 decimals, the EU's property names, 25 MB). Fix any plot it names.
3. **Assess risk** (reviewer or admin): the EUDR Article 10 criteria, pre-filled from the data. Set a level for each, write a finding for anything medium or high, record mitigation steps, conclude, and sign. Each save is a new version; none can be edited.
4. **Declare shipment**. It needs no open critical problems, a risk assessment concluding negligible risk, and a plot file that passes the EU check. Declaring freezes the evidence pack, GeoJSON and risk assessment and locks the shipment.
5. **Share with your buyer**: make a private link for the EU importer. They open the frozen evidence without an account, download the GeoJSON for the EU system, and send back their DDS reference number. Click **Use as TRACES reference** to record it. Links expire, can be revoked, and stop working if the declaration is withdrawn. No national ID or phone numbers are shared.
6. Need to change something? An admin clicks **Withdraw to amend** with a reason. The old version is kept; declaring again makes a new one. In the EU system a filed DDS can only be withdrawn or amended within 72 hours of its reference number, so act quickly.

## Trying the declare and buyer flow on sample data

To see a shipment that passes every check without entering everything by hand, run this on your **local** database (it refuses to touch Neon):

```powershell
cd eudr_core
Remove-Item Env:EUDR_DATABASE_URL -ErrorAction SilentlyContinue
python -m scripts.seed_compliant
```

Sign in at http://localhost:3000 with `compliant@alatrace.test` / `sample-password-2026` and open shipment **ALA-SAMPLE-0001** (100/100, not yet declared). Then assess risk, declare, make a buyer link, open it in a private window, send a DDS reference as the buyer, use it, and revoke the link. Run the script again for a fresh shipment. Its deforestation results are sample data written straight into the database.

## Field kit, imports and consent

- **Field kit** (`/field`, also in the sidebar): a phone page for field agents that works without signal. Register farmers with consent, map a farm by standing on each corner, and walk its boundary with GPS. Everything is saved on the phone and sent when there's signal. Sign in once while online. On Android, Chrome's menu > Add to home screen installs it like an app.
- **Import** (`/import`): upload farmers as a CSV (download the template on the page) and farm boundaries as GeoJSON or KML. You see every row's result before anything is saved; uploading the same file again skips rows already imported.
- **Consent and personal data:** each farmer's page shows whether consent is recorded and lets you record or withdraw it. Admins can download everything held on a farmer and remove their name, phone and ID on request (farms and quantities stay as shipment evidence).
- **Privacy policy and terms:** at `/privacy` and `/terms`, linked from the landing page and sign-up. Have a lawyer read them before you rely on them.

## Boundary walks (WalkProof)

Extra proof that a plot's boundary was physically walked. It never changes the readiness score.

1. A field agent walks the plot's edge with a GPS app recording (e.g. GPS Logger or OsmAnd on Android), all the way round, back to the start.
2. Export the track as GPX (or GeoJSON) and upload it on the farm's page under **Boundary walk**.
3. Ala Trace checks the walk against the drawn boundary and for signs it wasn't really walked (speed, timestamps, GPS accuracy). The result shows on the farm and in the evidence pack.

A file without timestamps (a boundary traced on a computer) or with poor GPS under heavy canopy goes to "needs review" instead of passing. Redrawing a boundary means it needs walking again. The video/3D step from the separate WalkProof service can be added later for walks that need review.

## Common snags

- **After this update:** run `python -m scripts.migrate` (adds updates `0004` declarations and waivers, `0005` boundary walks, `0006` risk assessments and buyer links, and `0007` farmer consent, imports and offline sync), locally and against Neon, and `pip install -r requirements.txt` (adds `defusedxml`).
- **Database update 0003 printed "unique index NOT created"**: a batch is in two shipments. Remove it from one of them, then run `python -m scripts.migrate` again.
- **Deforestation shows "only a DEMO screening result"**: demo results no longer count once screening is real. Run **Screen this plot** again with Whisp switched on.
- **Backend won't start on Vercel: "EUDR_JWT_SECRET is missing…"**: add `EUDR_JWT_SECRET` in Vercel → Settings → Environment Variables and redeploy.

- **Signed out straight after signing in**: `NEXT_PUBLIC_API_URL` is still set in `eudr_web/.env.local`. Delete that line and restart `npm run dev`.
- **"Can't reach the server"**: the backend isn't running on port 8000.
- **`relation "audit_events" does not exist`**: run `python -m scripts.migrate`.
- **"Too many wrong passwords"**: wait 15 minutes, or use Forgot password.
- **Invitation emails don't arrive on Vercel**: check `EUDR_EMAIL_BACKEND=resend`, the API key, and that the `EUDR_EMAIL_FROM` domain is verified in Resend.
- **Upload says storage is unavailable**: check the five `EUDR_S3_*` values.
- **Whisp says the key is wrong or expired**: keys last 365 days; create a new one on whisp.openforis.org.
