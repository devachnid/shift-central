from django import template

from leave.services import hours

register = template.Library()


@register.filter
def hm(seconds):
    return hours.fmt(seconds or 0)


@register.filter
def plain_hours(value):
    return hours.plain(value)


@register.filter
def hours_hm(value):
    """Decimal hours (an allowance figure) as hours and minutes."""
    return hours.fmt(hours.from_hours(value))


@register.filter
def get_item(mapping, key):
    return (mapping or {}).get(key)


@register.filter
def year_label(value):
    from leave.services import years
    return years.label(value)


@register.filter
def pluralize_text(number):
    """"s" unless the number, given as text, is exactly one: 1 day, 0.5 days, 21.7 days."""
    return "" if str(number) == "1" else "s"


@register.filter
def months_text(value):
    """A scheme's months as they are entered: "2 months", "1 month", "1.5 months"."""
    number = f"{value.normalize():f}" if value else "0"
    return f"{number} month{'' if number == '1' else 's'}"


@register.filter
def sick_days(part):
    """One share of a sickness entry (leave.services.sick_pay.split): in
    working days, or in hours when the average day is not known."""
    if part["days"] is None:
        return hours.fmt(part["seconds"])
    return f"{part['days']} day{pluralize_text(part['days'])}"
