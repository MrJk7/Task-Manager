# Heshela Tasks (simple version)

Give a task (task, type, person, deadline, file links) -> the person marks it Done -> you Approve or Send back.

- Everyone sees tasks they gave or received. Admins see all, and manage people and task types under Team.
- Team also shows each person's completed and pending counts.
- You cannot assign a task to yourself. If a task giver is turned off, an Admin approves instead.
- WhatsApp opens with a ready message; you tap Send. There are no automatic alerts.

## 1. Try it on your computer
Needs Python 3.11 or newer. In this folder (Windows):

    py -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python manage.py demo
    python run.py

Open http://127.0.0.1:5000. Before real use: stop the app, delete the `data` folder, then run
`python manage.py create-admin`.

## 2. Put it online (VPS)
You need a Linux VPS with Docker and Docker Compose, and a domain or subdomain whose DNS points to it.
Open ports 80 and 443.

    cp .env.example .env        # fill in DOMAIN and SECRET_KEY
    docker compose up -d --build
    docker compose exec web python manage.py create-admin

Open https://your-domain. HTTPS certificates are set up by Caddy.
To update: replace the code, take a backup, then `docker compose up -d --build`.

## 3. Daily backup off the VPS
1. Install rclone, run `rclone config` to connect Google Drive or other storage, and set `RCLONE_DEST` in `.env`.
2. Run `./scripts/backup.sh` once and confirm the file arrives.
3. Run `crontab -e` as the same user and add (use your folder path; the time is the server's time):

       15 2 * * * /opt/heshela/scripts/backup.sh >> /opt/heshela/backup.log 2>&1

Backups contain staff data. Keep the storage private. Old files in remote storage are not deleted automatically.
Check the log regularly: a failed backup does not send an alert.

## 4. Restore
Put the backup file in `backups/` (download it with `rclone copy` if needed), then:

    docker compose stop web
    chmod 755 backups && chmod 644 backups/FILE.db
    docker compose run --rm -v "$PWD/backups:/restore:ro" web python manage.py restore /restore/FILE.db
    docker compose up -d
    chmod 700 backups

The previous database is kept as `simple.db.before-restore` in the data volume.
Practise a restore on a test server before relying on it.

## Tests
    pip install pytest
    python -m pytest -q

