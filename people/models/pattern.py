from django.db import models

from .person import Person


class WorkingPattern(models.Model):
    """A copy of one version of a person's working week in Practice HR
    (PAT-09): what a GP's day of leave costs, and what anyone else's costs
    while the rota for its week is not set. The sync replaces a person's rows with what Practice HR sends;
    nothing here is edited, because Practice HR is where a pattern is kept
    and audited.

    `days` maps a weekday ("0" for Monday to "6" for Sunday) to its morning
    and afternoon as Practice HR sends them: ["4.00", "3.50"], in hours, or
    in sessions for a GP. A weekday that is missing is not worked."""
    person = models.ForeignKey(Person, on_delete=models.CASCADE, related_name="patterns")
    effective_from = models.DateField()
    days = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["effective_from"]
        constraints = [models.UniqueConstraint(fields=["person", "effective_from"],
                                               name="one_pattern_per_person_per_date")]

    def __str__(self):
        return f"Working pattern from {self.effective_from:%-d %b %Y}"
