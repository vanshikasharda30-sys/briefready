# Deployment

**Status: not deployed yet.** It needs accounts that belong to the team. The configuration below is ready but has not been run on these services.

Order: database, API, website. All three have free plans.

## 1. Database: Supabase

1. Create a project and save the database password in a password manager.
2. Click **Connect** at the top of the project and copy the **Session pooler** string. It looks like this:

```text
postgresql://postgres.PROJECT_REF:[YOUR-PASSWORD]@POOLER-HOST.pooler.supabase.com:5432/postgres
```

The user name must be `postgres.PROJECT_REF`, not `postgres`. Copy the host from Supabase; do not guess it. Supabase's direct address (`db.PROJECT_REF.supabase.co`) is IPv6 only by default. See [Supabase's guide](https://supabase.com/docs/guides/database/connecting-to-postgres).

### The password

The simplest way is two separate values on Render:

- `DATABASE_URL`: the string exactly as copied, still containing `[YOUR-PASSWORD]`
- `DATABASE_PASSWORD`: the database password as plain text, with no brackets, quotes or encoding

You can instead put the password inside `DATABASE_URL` and leave `DATABASE_PASSWORD` empty. Then remove the brackets and URL-encode special characters.

A free Render database also works, but Render [deletes it after 30 days plus a grace period](https://render.com/docs/free).

## 2. API: Render

1. Choose **New > Blueprint** and select this repository. Render reads `render.yaml`.
2. Fill in the values it asks for:
   - `DATABASE_URL` and `DATABASE_PASSWORD`: from step 1
   - `ALLOWED_ORIGINS`: your Vercel address. Use `http://localhost:3000` until you have it
   - `OPENAI_API_KEY`: optional; leave empty for the rule engine
3. When it is live, open `https://YOUR-API.onrender.com/api/health`. It should show `{"status":"ok"}`.

To change a value later, open the service, then **Environment**. Render does not ask again for an existing service.

Each start checks the settings and the database connection, runs migrations, then starts the server. Free Render services sleep when idle, so the first request can be slow. Open the site a few minutes before a presentation.

## 3. Website: Vercel

1. Import this repository.
2. Set **Root Directory** to `frontend`.
3. Add the environment variable `BACKEND_URL` with your Render address, without `/api`.
4. Deploy.

`BACKEND_URL` is read during the build. If you change it, redeploy.

## 4. Check it

- [ ] **Try the demo** opens the dashboard
- [ ] Refreshing the page keeps you signed in
- [ ] The WhatsApp change can be applied, and the PDF downloads
- [ ] A new account can sign up, sign out and sign in
- [ ] `COOKIE_SECURE` is `true` on Render
- [ ] With an OpenAI key: a new project with live AI allowed is labelled "Live AI: <model>", not "Built-in rule engine"

Then add the live address to the README.

## If something fails

| Symptom | Likely cause |
| --- | --- |
| Every action fails on the website | `BACKEND_URL` is wrong, or was changed without a redeploy |
| `CONFIGURATION ERROR` in the Render log | A variable is missing or malformed. The message says which one |
| `refused the password` | The server and user are right, the password is not. Set `DATABASE_PASSWORD`, or reset the password in Supabase |
| `Supabase does not know this user or host` | Copy the Session pooler string again |
| `direct address, which is IPv6 only` | Use the Session pooler string |
| Sign-in works but is forgotten at once | `COOKIE_SECURE=true` on a site without HTTPS |
| Results always say "Built-in rule engine" | No key, no consent for that project, or a demo workspace |
| Results show a "Live AI was not available" notice | Check the key, the model name and the account's credit |

Set a spending limit in your OpenAI account before adding a key to a public site.
