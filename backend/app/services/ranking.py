from ..timezone import today_in_india


def rank_event(event: dict, profile) -> tuple[int, str]:
    eligibility = str(event.get("eligibility_label") or "UNCLEAR").upper()
    registration_status = str(event.get("registration_status") or "UNVERIFIED").upper()
    if registration_status in {"CLOSED", "CANCELLED"}:
        return 0, f"Not recommended: registration is {registration_status.lower()}."
    if eligibility == "NOT ELIGIBLE":
        return 0, "Not recommended: " + str(event.get("eligibility_reason") or "profile does not meet the stated eligibility rules")

    score = 42
    reasons = []
    profile_terms = {
        item.strip().lower()
        for item in (*getattr(profile, "interests", []), *getattr(profile, "skills", []))
        if item.strip()
    }
    tags = {str(tag).lower() for tag in event.get("tags", [])}
    event_text = " ".join(
        [str(event.get("title", "")), event.get("description") or "", *event.get("tags", [])]
    ).lower()
    matches = sorted(term for term in profile_terms if term in event_text or term in tags)
    if matches:
        score += min(28, 10 + 6 * len(matches))
        reasons.append(f"Matches your interests: {', '.join(matches[:3])}")

    if eligibility == "ELIGIBLE":
        score += 12
        reasons.append("the listed eligibility explicitly includes your student profile")
    elif eligibility == "LIKELY ELIGIBLE":
        score += 6
        reasons.append("no stated eligibility conflict was found")
    else:
        score -= 8
        reasons.append("eligibility is unclear, so confirm with the organiser")

    event_mode = str(event.get("event_format") or "Unknown")
    preferred_mode = getattr(profile, "participation_mode", "Any")
    if preferred_mode != "Any" and event_mode == preferred_mode:
        score += 8
        reasons.append(f"matches your {preferred_mode.lower()} preference")
    elif event_mode == "Online" and getattr(profile, "open_to_remote", True):
        score += 4
        reasons.append("online participation is available")

    profile_team = str(getattr(profile, "team_size", "") or "").strip()
    event_team = str(event.get("team_size") or "").strip()
    if profile_team and event_team and profile_team.replace(" ", "") == event_team.replace(" ", ""):
        score += 7
        reasons.append("team size matches your preference")

    deadline = event.get("registration_deadline")
    if deadline:
        days_left = (deadline.date() - today_in_india()).days
        if 0 <= days_left <= 7:
            score += 8
            reasons.append("registration closes within a week")
        elif 7 < days_left <= 14:
            score += 5
            reasons.append("registration closes within two weeks")

    if event.get("prize_pool"):
        score += 3
        reasons.append("the listing includes a prize or reward")

    start_at = event.get("start_at")
    if start_at:
        days_until = (start_at.date() - today_in_india()).days
        if 0 <= days_until <= 60:
            score += 4
            reasons.append("event date falls within the next 60 days")
    return max(0, min(100, score)), "; ".join(reasons) or "Relevant technical opportunity; details are limited."
