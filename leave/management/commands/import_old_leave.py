"""Book the approved future leave in the old leave system's CSV export,
once, before go-live (leave.services.old_import). With --dry-run it says
what a run would do and keeps nothing. A second run books nothing twice,
so the export can be taken again on the day of the switch."""

from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from leave.services import old_import

HEADINGS = (("booked", False, "Booked", "Would book"),
            ("booked", True, "Booked, with a cost to check", "Would book, with a cost to check"),
            ("left", False, "Left for you to enter by hand", "Left for you to enter by hand"),
            ("already", False, "Already here from an earlier run", "Already here from an earlier run"))


class Command(BaseCommand):
    help = "Book the approved future leave in the old leave system's CSV export (--dry-run changes nothing)"

    def add_arguments(self, parser):
        parser.add_argument("--file", required=True, help="The export, a .csv file")
        parser.add_argument("--as", dest="manager", required=True, metavar="EMAIL",
                            help="The all-teams manager the bookings are made as: their login's email")
        parser.add_argument("--dry-run", action="store_true", help="Say what a run would do, and keep nothing")
        parser.add_argument("--skip", action="append", type=int, default=[], metavar="ID",
                            help="Leave out the row with this id in the export (repeat for more)")
        parser.add_argument("--match", action="append", default=[], metavar="NAME=EMAIL",
                            help="The old system's name for someone, and their work email here (repeat for more)")

    def handle(self, *args, **options):
        user = User.objects.filter(email__iexact=options["manager"], is_active=True).first()
        if user is None:
            raise CommandError(f"No login here has the email {options['manager']}")
        if not user.is_all_teams_manager:
            raise CommandError(f"{user.email} is not an all-teams manager, so cannot book everyone's leave")
        matches = {}
        for pair in options["match"]:
            name, sep, email = pair.partition("=")
            if not sep or not name.strip() or not email.strip():
                raise CommandError(f"--match takes NAME=EMAIL, not {pair!r}")
            matches[name] = email
        try:
            text = Path(options["file"]).read_text(encoding="utf-8-sig", newline="")
        except PermissionError:
            # deploy/manage runs this as the shift-central user, which cannot enter /root or a home folder
            raise CommandError(f"Could not read {options['file']}: permission denied. This command runs as the shift-central "
                               "user, which cannot read /root or a home folder. Move the file into /var/lib/shift-central "
                               "and give it to that user: chown shift-central:shift-central <the file>") from None
        except (OSError, UnicodeDecodeError) as e:
            raise CommandError(f"Could not read {options['file']}: {e}") from None
        try:
            lines = old_import.run(user, text, skip=options["skip"], matches=matches, dry_run=options["dry_run"])
        except old_import.FileError as e:
            raise CommandError(str(e)) from None
        dry = options["dry_run"]
        if dry:
            self.stdout.write("Dry run: nothing has been changed.")
        for outcome, check, done, would in HEADINGS:
            rows = [r for r in lines if r.outcome == outcome and r.check == check]
            if not rows:
                continue
            self.stdout.write(f"\n{would if dry else done}, {len(rows)}:")
            for r in rows:
                self.stdout.write(f"  {r.old_id}  {r.what}" + (f": {r.detail}" if r.detail else ""))
        deleted = sum(1 for r in lines if r.outcome == "deleted")
        self.stdout.write(f"\n{deleted} deleted in the old system, and not booked.")
