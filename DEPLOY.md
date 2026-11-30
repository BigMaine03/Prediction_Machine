# Putting Prediction Machine online

```
 GitHub Actions (daily)                      Render (free)
 jobs/refresh.py                             ┌───────────────────────────┐
  · scrape UFCStats results + next cards     │ prediction-machine (site)  │◀── visitors
  · run the models, log picks                │ prediction-machine-api     │
          │                                  └─────────────┬─────────────┘
          ▼                                                ▼
                 Neon Postgres (free): your database, copied from your laptop
```

- **Neon** holds the database (free, no expiry, 1 GB; yours is about 180 MB).
- **GitHub Actions** runs `jobs/refresh.py` every morning. It scores finished fights and saves
  predictions for the next 2 cards to the `card_predictions` table.
- **Render** hosts the API and the website. The API only *reads* stored cards, so it never scrapes or
  launches a browser. Head to Head still runs your models live.
- The free API **sleeps after 15 idle minutes**. The first visit after that takes about a minute,
  and the site shows a "Waking up the server" banner while it does.

Your laptop setup doesn't change. With no `DATABASE_URL` set, everything still uses your local database.

---

## Step 0: Push the new code

From the project folder:

```bash
cd ~/Desktop/Prediction_Machine_github
unzip -o deploy.zip && rm deploy.zip

# Tidy up debug leftovers that got committed (your files on disk stay).
git rm -r -q --cached ledger-update debug_event_hidden.html debug_event_hidden.png \
  debug_event_visible.html debug_event_visible.png
rm -rf ledger-update debug_event_*.html debug_event_*.png

git add -A
git commit -m "Add hosting: refresh job, hosted API mode, Render + GitHub Actions config"
git push
```

## Step 1: Create the Neon database

1. Sign up at **neon.com** (GitHub login works).
2. Create a project. Name it `prediction-machine`, pick **Postgres 17** (or the default), and choose
   region **AWS US West 2 (Oregon)**. Render's free services run in Oregon by default, so this keeps
   the API close to the database.
3. On the project dashboard, click **Connect** and copy the connection string. It looks like:
   `postgresql://neondb_owner:XXXX@ep-something.us-west-2.aws.neon.tech/neondb?sslmode=require`

> 🔒 **This string contains your database password.** Never put it in a file in the repo (it's public).
> It only goes into GitHub Secrets, Render's settings, and your own Terminal. If it ever leaks, reset
> the password in Neon (Roles → Reset password).

In Terminal, save it in a variable for the next steps (only for this Terminal window):

```bash
export NEON_URL='paste-the-connection-string-here'
```

## Step 2: Copy your laptop database to Neon

```bash
cd ~/Desktop/Prediction_Machine_github
pg_dump -Fc --no-owner --no-privileges -d manas_ufc_pred_machine -f ufc.dump
pg_restore --no-owner --no-privileges -d "$NEON_URL" ufc.dump
```

A few warnings during restore are normal (for example about extensions or `public` schema
comments). Check that the data arrived:

```bash
psql "$NEON_URL" -c "SELECT (SELECT count(*) FROM fighters) AS fighters, (SELECT count(*) FROM fights) AS fights, (SELECT count(*) FROM card_picks) AS picks;"
```

The numbers should match your local database. Then delete the dump file (`rm ufc.dump`) so it
doesn't end up on GitHub.

> If `pg_restore` says `unsupported version`, your local `pg_dump` is older than Neon expects. Send the
> error to Claude.

## Step 3: Fill in the first predictions (from your laptop)

This runs the same job GitHub will run daily, against Neon:

```bash
DATABASE_URL="$NEON_URL" python3 jobs/refresh.py --skip-results
```

It should end with `saved N bouts` for 2 cards and `Refresh finished.`

## Step 4: Turn on the daily GitHub job

1. On GitHub, open your repo → **Settings → Secrets and variables → Actions → New repository secret**.
   Name: `DATABASE_URL`. Value: the Neon connection string.
2. Go to the **Actions** tab. If asked, click **I understand my workflows, enable them**.
3. Click **Refresh predictions → Run workflow** to test it now. A run takes 5–15 minutes. Click it to
   watch the log. A green check means it worked.

> If the log shows UFCStats pages that never load (`page never finished loading` or
> `0 fight page(s)`), UFCStats may be blocking GitHub's servers. Then run the job from your laptop
> instead, before and after each event: `DATABASE_URL="$NEON_URL" python3 jobs/refresh.py`.

GitHub turns off scheduled jobs in public repos after **60 days with no commits**. If predictions stop
updating, push any small change or re-enable the workflow in the Actions tab.

## Step 5: Deploy the API and website on Render

1. Sign up at **render.com** with GitHub, and allow it to access the `Prediction_Machine` repo.
2. **New → Blueprint**, pick the repo. Render reads `render.yaml` and lists 2 services.
3. It asks for 2 values:
   - **DATABASE_URL** (for `prediction-machine-api`): the Neon connection string.
   - **VITE_API_URL** (for `prediction-machine`): `https://prediction-machine-api.onrender.com`
4. Click **Apply** / **Deploy**. The API takes a few minutes (it installs the ML libraries). The site
   is quicker.
5. Open the API service. Its URL is shown at the top. Visit `<that URL>/api/health`. You should see
   `"mode":"hosted"`.
   - **If the URL isn't exactly** `https://prediction-machine-api.onrender.com` (Render adds a suffix
     when a name is taken), open the **prediction-machine** site service → **Environment**, set
     `VITE_API_URL` to the real API URL, and click **Manual Deploy → Deploy latest commit**.
6. Open the **prediction-machine** site URL. That's your public website. 🎉

From now on, every `git push` redeploys both services automatically.

## Step 6: Show it off

- Add the site link to the top of your GitHub README and to your resume's UFC project line.
- Visit it once before an interview or application so it's awake when someone clicks.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| Site says "Cannot reach the API" | Wrong `VITE_API_URL` (Step 5.5), or the API is still waking up. Wait a minute and refresh. |
| Upcoming Card: "No predictions stored for this card yet" | The refresh job hasn't run yet. Do Step 3 or run the workflow by hand. |
| API deploy fails installing packages | Send Claude the end of the Render build log. |
| Track Record never updates | Check the Actions tab for failed runs (red X) and open the log. |
| Neon says compute quota reached | The free plan resets monthly. The site's usage is light, so this is unlikely. |

## Changing things later

- **Retrained the models?** Commit the new `Models/artifacts/*.joblib`. If you upgraded scikit-learn,
  xgboost or joblib to train them, update the pins in `requirements-api.txt` to match.
- **Use the hybrid model on the site:** set `UFC_USE_HYBRID` to `1` on the Render API service and as a
  repository **variable** (not secret) named `UFC_USE_HYBRID` on GitHub.
