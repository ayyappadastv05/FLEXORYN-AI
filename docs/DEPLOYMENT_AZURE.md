# Deployment guide: Microsoft Azure

Target layout: the **API** on Azure App Service (Linux, Python), the **web app** on Azure Static Web Apps, **PostgreSQL** on Azure Database for PostgreSQL Flexible Server, **uploads** on Azure Blob Storage. Names below are examples; replace `fitnexa` with your own prefix (App Service names are global).

```
Browser --HTTPS--> Static Web Apps (React)
Browser --HTTPS + JWT--> App Service (Django, gunicorn) --> PostgreSQL Flexible Server
                                             |--> Blob Storage (photos, manuals)
                                             |--> Gemini API (server side only)
Razorpay --signed webhook--> App Service
```

## 1. Resource group and database

```bash
az login
az group create -n fitnexa-rg -l centralindia
az postgres flexible-server create -g fitnexa-rg -n fitnexa-db --tier Burstable --sku-name Standard_B1ms \
  --version 16 --admin-user fitnexaadmin --admin-password '<strong password>' --public-access 0.0.0.0
az postgres flexible-server db create -g fitnexa-rg -s fitnexa-db -d fitnexa
```

The database must be UTF-8. Azure creates new databases as UTF8 by default; confirm with `SHOW server_encoding;`. `--public-access 0.0.0.0` lets Azure services connect; for production prefer a private endpoint or add only the App Service outbound IPs. Automated backups are on by default (7 days; raise `--backup-retention` up to 35). Test a restore once before the demo.

## 2. Blob storage for uploads

> **Progress photos are not stored in Blob Storage in this version.** They are written to `PRIVATE_MEDIA_ROOT`. On App Service set it to a persistent path (for example `/home/site/private_media`) and run a single instance, or replace `apps/core/storage.py::private_storage()` with a *private* blob container (no public access, served only through the API). Never point it at a public container.

```bash
az storage account create -g fitnexa-rg -n fitnexastore1 -l centralindia --sku Standard_LRS --allow-blob-public-access false
az storage container create --account-name fitnexastore1 -n fitnexa-media --auth-mode login
az storage account show-connection-string -g fitnexa-rg -n fitnexastore1 --query connectionString -o tsv
```

Keep the connection string for step 3. The container stays private; the API serves files.

## 3. API on App Service

```bash
az appservice plan create -g fitnexa-rg -n fitnexa-plan --is-linux --sku B1
az webapp create -g fitnexa-rg -p fitnexa-plan -n fitnexa-api --runtime "PYTHON:3.12"
az webapp config set -g fitnexa-rg -n fitnexa-api --startup-file "bash startup.sh"
cd backend && zip -r ../api.zip . -x ".venv/*" "media/*" ".env" "__pycache__/*" && cd ..
az webapp deploy -g fitnexa-rg -n fitnexa-api --src-path api.zip --type zip
```

Set the settings (App Service, Environment variables). Never commit these:

| Setting | Value |
|---|---|
| `SCM_DO_BUILD_DURING_DEPLOYMENT` | `true` (installs `requirements.txt`) |
| `DJANGO_DEBUG` | `0`. With debug off the mock payment gateway is refused and secure cookies, HTTPS redirect and HSTS are on |
| `DJANGO_SECRET_KEY` | new random 50+ character value |
| `DJANGO_ALLOWED_HOSTS` | `fitnexa-api.azurewebsites.net` (and your custom domain) |
| `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` | the Static Web Apps origin, e.g. `https://<name>.azurestaticapps.net` |
| `FRONTEND_BASE_URL` | same origin; used in QR links (entrance QR and machine QR) |
| `PRIVATE_MEDIA_ROOT` | persistent folder for progress photos |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_SSLMODE` | `fitnexa`, `fitnexaadmin`, your password, `fitnexa-db.postgres.database.azure.com`, `5432`, `require` |
| `AZURE_STORAGE_CONNECTION_STRING`, `AZURE_STORAGE_CONTAINER` | from step 2, `fitnexa-media` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | from Google AI Studio |
| `RAZORPAY_KEY_ID`, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET` | Razorpay **test** keys while demonstrating |

`startup.sh` runs `collectstatic` and `migrate` and then starts gunicorn. Check `https://fitnexa-api.azurewebsites.net/api/health/` and `/api/docs/`.

Load initial data once, over SSH (`az webapp ssh`):

```bash
python manage.py load_exercise_library
python manage.py seed_demo --force      # demo gym, for presentations only
# or create a real administrator instead:
python manage.py createsuperuser        # then set role to admin in /admin/
```

Daily jobs (App Service WebJob, or an Azure Function timer): `python manage.py run_maintenance_checks` and `python manage.py expire_memberships`.

## 4. Web app on Static Web Apps

Build with the API address baked in:

```bash
cd frontend
echo "VITE_API_BASE_URL=https://fitnexa-api.azurewebsites.net" > .env.production
npm ci && npm run build
az staticwebapp create -g fitnexa-rg -n fitnexa-web -l eastasia --sku Free
npx @azure/static-web-apps-cli deploy ./dist --deployment-token "$(az staticwebapp secrets list -g fitnexa-rg -n fitnexa-web --query properties.apiKey -o tsv)" --env production
```

`public/staticwebapp.config.json` is copied into `dist` and makes React Router deep links such as `/admin/payments` and `/scan/<token>` work. Add the resulting origin to `CORS_ALLOWED_ORIGINS` on the API and restart it.

## 5. Razorpay

1. Razorpay dashboard (Test mode): copy the Key Id and Key Secret into the App Service settings.
2. Webhooks: add `https://fitnexa-api.azurewebsites.net/api/payments/webhook/`, choose `payment.captured` and `payment.failed`, set a secret, and put the same value in `RAZORPAY_WEBHOOK_SECRET`.
3. Pay with a Razorpay test card or UPI id. The membership activates only after the server verifies the signature (checkout response or webhook). Replaying the same webhook does not activate twice.

## 6. Go-live checklist

- [ ] `DJANGO_DEBUG=0`, new secret key, no `.env` in the package
- [ ] HTTPS only; custom domain and certificate if used
- [ ] Database backup restore tested; retention set
- [ ] Demo mode off (`DEMO_MODE` unset with `DJANGO_DEBUG=false`) and the demo accounts removed or re-passworded on any public site
- [ ] Email (SMTP) filled in and `python manage.py test_email --to you@example.com` succeeds, see `docs/EMAIL_SMTP_SETUP.md` (Azure blocks port 25; use 587 or 465). `python manage.py check --deploy` shows no `accounts.E` errors.
- [ ] Gemini key has a spend cap; chat limit set under Admin, Settings
- [ ] Razorpay webhook receives a test event (check Admin, Payments, event trail)
- [ ] Application Insights or log stream enabled (`az webapp log tail -g fitnexa-rg -n fitnexa-api`)
- [ ] Admin password strong; staff accounts created from Admin, Staff accounts

## 7. Cost note

Static Web Apps Free, App Service B1, PostgreSQL Burstable B1ms and LRS storage together cost roughly a few thousand rupees a month. Stop the App Service and PostgreSQL server when not demonstrating (`az webapp stop`, `az postgres flexible-server stop`).
