"""A staffing rule: the least number of people a team, a department or
both must have on the rota on the days it names. The grid warns a manager
about a day that falls short (shifts.services.staffing)."""

from django.conf import settings
from django.db import models


class StaffingRule(models.Model):
    class Kind(models.TextChoices):
        START_BY = "start_by", "Starting by a time"
        FINISH_AT = "finish_at", "Working until a time"
        WORKING = "working", "Working that day"
        THROUGHOUT = "throughout", "Present all through"

    kind = models.CharField(max_length=10, choices=Kind.choices)
    # One or both. A team counts the people in it; a department counts the
    # shifts tagged with it; both together count that team's shifts so tagged.
    team = models.ForeignKey("people.Team", null=True, blank=True, on_delete=models.CASCADE, related_name="staffing_rules")
    department = models.ForeignKey("people.Department", null=True, blank=True, on_delete=models.CASCADE, related_name="staffing_rules")
    minimum = models.PositiveSmallIntegerField(default=1)
    # START_BY: shifts starting at or before `time`. FINISH_AT: shifts ending
    # at or after it. THROUGHOUT: on shift from `time` to `until` with no gap.
    time = models.TimeField(null=True, blank=True)
    until = models.TimeField(null=True, blank=True)
    weekdays = models.CharField(max_length=7, default="01234")   # digits, Monday is 0
    count_wfh = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    note = models.CharField(max_length=80, blank=True, default="")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["team__display_order", "team__name", "department__display_order", "department__name", "kind", "time", "pk"]

    def __str__(self):
        return f"{self.scope}: {self.requirement}"

    @property
    def scope(self):
        return " · ".join(x.name for x in (self.team, self.department) if x is not None)

    @property
    def requirement(self):
        """"at least 2 starting by 08:00", as the settings list reads."""
        n = f"at least {self.minimum}"
        if self.kind == self.Kind.START_BY:
            return f"{n} starting by {self.time:%H:%M}"
        if self.kind == self.Kind.FINISH_AT:
            return f"{n} working until {self.time:%H:%M}"
        if self.kind == self.Kind.THROUGHOUT:
            return f"{n} all through {self.time:%H:%M} to {self.until:%H:%M}"
        return f"{n} working"

    @property
    def weekday_names(self):
        names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
        if self.weekdays == "01234":
            return "Mon to Fri"
        if self.weekdays == "0123456":
            return "Every day"
        return ", ".join(names[int(d)] for d in self.weekdays)
