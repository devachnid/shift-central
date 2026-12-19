"""What base.html needs: the role flags and this release's nav items. An
item appears only when its spec has built it; later specs append here."""

from django.conf import settings

from messaging.services import messages as message_service
from messaging.services import outbox
from people.services import access


# The phone's bottom bar holds these three and Menu; Menu lists everything.
PHONE_BAR = ("rota", "time-off", "messages")


def _items(request, role, badges):
    path = request.path
    rota_children = [{"label": "Open shifts", "url": "/rota/open/"}]
    if role != "staff":
        rota_children += [{"label": "Who's in today", "url": "/rota/today/"}, {"label": "Time off…", "url": "/time-off/add/", "dialog": True}]
    items = [{"key": "rota", "label": "Rota", "icon": "calendar", "url": "/rota/",
              "active": path.startswith("/rota/"), "children": rota_children},
             {"key": "staff", "label": "Staff", "icon": "people", "url": "/staff/",
              "active": path.startswith("/staff/"),
              "children": [{"label": "Allowances", "url": "/staff/allowances/"}] if role != "staff" else []}]
    if role != "staff":
        items.append({"key": "departments", "label": "Departments", "icon": "tag",
                      "url": "/departments/", "active": path.startswith("/departments/"),
                      "children": []})
    leave_children = [{"label": "Requests", "url": "/time-off/"}, {"label": "My leave", "url": "/time-off/mine/"},
                {"label": "Year planner", "url": "/time-off/planner/"}]
    if role != "staff":
        leave_children += [{"label": "Waiting for approval", "url": "/time-off/approve/"}, {"label": "Bank holidays", "url": "/time-off/bank-holidays/"},
                     {"label": "Blackouts", "url": "/time-off/blackouts/"},
                     {"label": "Past schedule", "url": "/time-off/past/"},
                     {"label": "Year end", "url": "/time-off/year-end/"}]
    items.insert(1, {"key": "time-off", "label": "Time off", "icon": "calendar-off", "url": "/time-off/",
                     "active": path.startswith("/time-off/"), "children": leave_children})
    report_children = ([{"label": "Dashboard", "url": "/reports/dashboard/"}, {"label": "Shifts", "url": "/reports/shifts/"},
                        {"label": "Staff by hour", "url": "/reports/staff-by-hour/"}] if role != "staff" else []) + [{"label": "Hours", "url": "/reports/hours/"}, {"label": "Leave", "url": "/reports/leave/"}]
    if role != "staff":
        report_children += [{"label": "Payroll", "url": "/reports/payroll/"}, {"label": "Sickness summary", "url": "/reports/sickness/"},
                            {"label": "Leave summary", "url": "/reports/leave-summary/"}, {"label": "Outbox", "url": "/outbox/"}]
    message_children = [{"label": "Inbox", "url": "/messages/"}]
    if role != "staff":
        message_children += [{"label": "Send a message…", "url": "/messages/new/", "dialog": True},
                             {"label": "Sent messages", "url": "/messages/sent/"}]
    items.append({"key": "messages", "label": "Messages", "icon": "mail", "url": "/messages/",
                  "active": path.startswith("/messages/"), "children": message_children})
    if role != "staff":
        items.append({"key": "outbox", "label": "Outbox", "icon": "outbox", "url": "/outbox/",
                      "active": path.startswith("/outbox/"), "children": []})
    items.append({"key": "notices", "label": "Notice board", "icon": "notice", "url": "/notices/",
                  "active": path.startswith("/notices/"), "children": []})
    items.append({"key": "uploads", "label": "Uploads", "icon": "folder", "url": "/uploads/",
                  "active": path.startswith("/uploads/"), "children": []})
    items.append({"key": "reports", "label": "Reports", "icon": "report", "url": "/reports/hours/",
                  "active": path.startswith("/reports/"), "children": report_children})
    if role != "staff":
        children = [{"label": "Activity log", "url": "/activity/"}]
        if role == "all":
            children.append({"label": "Log in logs", "url": "/activity/logins/"})
        items.append({"key": "activity", "label": "Activity logs", "icon": "history",
                      "url": "/activity/", "active": path.startswith("/activity/"),
                      "children": children})
        items.append({"key": "settings", "label": "Settings", "icon": "settings", "url": "/settings/leave-types/",
                      "active": path.startswith("/settings/"),
                      "children": [{"label": "Leave types", "url": "/settings/leave-types/"}, {"label": "Leave settings", "url": "/settings/leave/"},
                                   {"label": "Staffing rules", "url": "/settings/staffing-rules/"}]})
    items.append({"key": "notifications", "label": "Notifications", "icon": "bell", "url": "/notifications/",
                  "active": path.startswith("/notifications/"), "children": []})
    for item in items:
        # A section with a fly-out lists every one of its pages there, the
        # one its heading opens included: no page is reached from the heading
        # alone. The phone's Menu shows the heading as a link already, so it
        # leaves these out ("own").
        if item["children"] and not any(child["url"] == item["url"] for child in item["children"]):
            item["children"].insert(0, {"label": item["label"], "url": item["url"], "own": True})
        item["badge"] = badges.get(item["key"], 0)
        item["phone"] = item["key"] in PHONE_BAR
    return items


def shell(request):
    user = getattr(request, "user", None)
    role = access.role(user) if user is not None and user.is_authenticated else "staff"
    badges = {"messages": message_service.unread_count(user) if user is not None else 0, "outbox": 0}
    if role != "staff":
        badges["outbox"] = outbox.failure_count(user)
    items = _items(request, role, badges) if user is not None and user.is_authenticated else []
    return {
        "settings_practice_hr_url": settings.PRACTICE_HR_URL,
        "help_url": settings.HELP_URL,
        "role": role,
        "is_manager": role != "staff",
        "is_all_teams": role == "all",
        "nav_items": items,
        # What the sections only Menu shows are waiting on (the Outbox's failures).
        "menu_badge": sum(item["badge"] for item in items if not item["phone"]),
    }
