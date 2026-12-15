#!/bin/sh
# Nightly copy of the database, kept 30 days, run by
# shift-central-backup.service as the shift-central user. Each copy is
# complete: staff names, emails, hours, allowances and managers' notes, and
# session keys that work as login cookies. So it is written readable by nobody
# else (umask 077) into the app's own state directory, which is closed too.
# systemd sets STATE_DIRECTORY from the unit's StateDirectory=.
set -eu
umask 077
state="${STATE_DIRECTORY:-/var/lib/shift-central}"
mkdir -p "$state/backups"

# With a name (deploy/update passes "before-update"): one extra copy of the
# database under that name and the time, so it neither replaces last night's
# copy nor is replaced by tonight's, nor by a second update the same day. The
# uploads are left to the nightly run: an update changes the database, not
# them. The copy is cleared after 30 days with the rest.
if [ -n "${1:-}" ]; then
    if [ ! -e "$state/db.sqlite3" ]; then
        echo "backup.sh: no database at $state/db.sqlite3 yet; nothing to copy"
        exit 0
    fi
    copy="$state/backups/db-$1-$(date +%F-%H%M%S).sqlite3"
    sqlite3 "$state/db.sqlite3" ".backup '$copy'"
    echo "  $copy"
    exit 0
fi

sqlite3 "$state/db.sqlite3" ".backup '$state/backups/db-$(date +%F).sqlite3'"
find "$state/backups" -name 'db-*.sqlite3' -mtime +30 -delete

# The uploaded documents (managers' papers on people), kept with the same care:
# one archive a night, 30 days, readable by nobody else (umask 077 above).
if [ -d "$state/media" ]; then
    # Exit 1 is tar's "a file changed as it was read" (an upload arriving): the
    # archive stands. Exit 2 and above is a real failure and stops the script.
    # Half-uploaded *.part files are left out.
    tar --exclude='*.part' -C "$state" -czf "$state/backups/media-$(date +%F).tar.gz" media || [ $? -eq 1 ]
    find "$state/backups" -name 'media-*.tar.gz' -mtime +30 -delete
fi
