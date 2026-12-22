"""Who is allowed to see whose record."""


def can_view(viewer_id, target_id, role, direct_reports):
    """Return True if the viewer may see the target's record."""
    # A missing ID is never allowed (this also stops "" == "" counting as "self").
    if not viewer_id or not target_id:
        return False

    # The HR admin sees everyone.
    if role == "hr_admin":
        return True

    # A manager sees their own record and their direct reports.
    if role == "manager":
        return viewer_id == target_id or target_id in direct_reports

    # An employee sees only their own record.
    if role == "employee":
        return viewer_id == target_id

    # Unknown role: deny.
    return False
