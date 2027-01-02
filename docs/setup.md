# What only you can set up

The code is finished, but some parts need an account, a key, or a person who looks. Each part is
off until you do its steps, and the rest of the app works without it. Do them in any order.

Keys go in `.env` on your laptop, which Git ignores. On AWS they go in the Parameter Store
([infra.md](infra.md)). Never put one in the code, in a chat or in a screenshot. If a key leaks, make a
new one and delete the old one.

| Part | What it needs | Cost | Without it |
| --- | --- | --- | --- |
| [Claude](#claude) | An API key | Cents a day, you set a limit | Photos count when code and place are right, and no AI helper |
| [Reminders](#reminders) | One key you make yourself | Free | No reminders |
| [Google](#google) | A Google Cloud project | Free | Password login, and a calendar link |
| [Online](#online) | An AWS account, a database, a place for the web app | About $30 to $40 a month for staging | It runs on your laptop |
| [Mail](#mail) | A domain, and Amazon SES | Cents, plus the domain | Links are printed in the worker's log |
| [Form videos](#form-videos) | An hour of watching | Free | They show, but nobody has checked them |
| [Photo check](#photo-check) | Photos that you take | Under a dollar | You don't know how often Claude is wrong |
| [Your phone](#your-phone) | The app online, because a camera needs https | Free | Tested in a browser on a computer only |

After a change in `.env`: `docker compose up -d --force-recreate api worker`.

## Claude

1. In the [Claude Console](https://platform.claude.com), add a little credit and set a monthly limit.
2. Make an API key. In `.env`: `ANTHROPIC_API_KEY=...` and `AI_ENABLED=true`.
3. Open a cooking quest and ask for ideas. Three recipes: it works.

## Reminders

1. From `apps/api`: `uv run python -m questbank.push_keys`. It prints a line for `.env`.
2. In the app, open Reminders, turn them on, and press the button for a test.

Keep this key. With a new one, everybody has to turn reminders on again. On an iPhone, first add the
app to the home screen: Safari allows notifications only there.

## Google

1. In the [Google Cloud console](https://console.cloud.google.com), make a project, and enable the
   Google Calendar API.
2. Fill in the consent screen. Keep it in testing, and add yourself as a test user.
3. Make an OAuth client of type "Web application". As redirect address, add
   `http://localhost:8000/auth/google/callback`, and later
   `https://<your web address>/api/auth/google/callback`.
4. In `.env`: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REDIRECT_URI`, and a `TOKEN_KEY`
   (`.env.example` says how to make one).

In testing, Google ends the calendar permission after seven days, and you connect again. Anybody
outside your list of test users needs Google's review of the app first.

## Online

Follow [infra.md](infra.md) from top to bottom: AWS, the database, Terraform, GitHub, Cloudflare.
Then do the last open lines of [readiness.md](readiness.md): restore a backup, roll back once, and see
one alarm ring.

To turn on the optional parts there:

1. Put the secrets in the Parameter Store first: `GOOGLE_CLIENT_SECRET`, `TOKEN_KEY`,
   `VAPID_PRIVATE_KEY`. A container that asks for a missing one doesn't start.
2. In `infra/terraform/envs/staging/terraform.tfvars`, which Git ignores:

   ```hcl
   ai_enabled       = true
   mail_from        = "QuestBank <hello@your-domain.example>"
   google_client_id = "..."
   more_secrets     = ["GOOGLE_CLIENT_SECRET", "TOKEN_KEY", "VAPID_PRIVATE_KEY"]
   ```

3. `terraform apply`, and copy the printed variables to GitHub's environment settings.

## Mail

1. Own a domain. In Amazon SES, in the same region as the app, add it as an identity, and put the
   records that SES shows into your DNS.
2. A new account is in the sandbox: it can only write to addresses you have confirmed. Ask for
   production access.
3. Set `MAIL_FROM` as above, and try "Forgot password".

## Form videos

Fourteen exercises have a video from YouTube, found by its title. Nobody has watched them yet.
Look at each one in the app: is it the right exercise, and does it play? To change one, write a new
migration, like `c87d02bff1eb`. A migration that has run is never edited.

## Photo check

Take the photos that `apps/api/evals/cases.toml` lists, honest ones and cheats, and follow
[evals.md](evals.md). Write the result in its table.

## Your phone

Online, open the app on your phone and add it to the home screen. Then: set up your gym, check in
there, check in from your sofa (it must say no), run a timer and leave the app for three minutes, and
log a set in flight mode.
