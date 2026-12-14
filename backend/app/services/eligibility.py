import re


def classify_eligibility(event: dict, profile) -> tuple[str, str]:
    text = str(event.get("eligibility") or "").strip()
    if not text or "not specified" in text.lower():
        return "UNCLEAR", "The event page does not state participant eligibility. Confirm with the organiser."

    student = (getattr(profile, "university", "") or "").lower()
    year = (getattr(profile, "degree_year", "") or "").lower()
    explicit_restriction = re.search(r"only\s+(?:students?\s+)?(?:from|at)\s+([^.;\n]+)", text, re.I)
    if explicit_restriction and student and not any(token in student for token in re.split(r"[,/]|\bor\b", explicit_restriction.group(1).lower())):
        return "NOT ELIGIBLE", f"The event is restricted to {explicit_restriction.group(1).strip()}; your profile lists {getattr(profile, 'university', 'a different institution')}."

    year_number = re.search(r"\b(first|1st|second|2nd|third|3rd|fourth|4th|final)[ -]?(?:year|yr)?\b", year)
    student_year = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4}.get(year_number.group(1)) if year_number else None
    restricted_years = re.search(r"only\s+(?:for\s+)?(?:final[- ]year|first[- ]year|second[- ]year|third[- ]year|fourth[- ]year|[1-4](?:st|nd|rd|th)[ -]year)", text, re.I)
    if restricted_years and student_year:
        phrase = restricted_years.group(0).lower()
        required = 4 if "final" in phrase else int(re.search(r"[1-4]", phrase).group())
        if student_year != required:
            return "NOT ELIGIBLE", f"The listing restricts participation to {phrase.replace('only ', '')}; your profile indicates year {student_year}."

    if re.search(r"open to all (?:students|undergraduates)|all (?:college )?students|students worldwide|anyone can participate|open to students", text, re.I):
        return "ELIGIBLE", "The extracted listing explicitly welcomes students or participants matching this profile."
    if re.search(r"invite[- ]only|invitation only|by invitation", text, re.I):
        return "UNCLEAR", "The listing is invite-only and does not establish that this profile has an invitation."
    if re.search(r"women only|female participants only|only women", text, re.I):
        return "UNCLEAR", "The listing has a gender-specific eligibility rule; the profile does not include the information needed to assess it."
    if explicit_restriction:
        return "UNCLEAR", f"The listing names a restricted institution or group ({explicit_restriction.group(1).strip()}); confirm that your profile qualifies."
    return "LIKELY ELIGIBLE", "The listing provides participation details but no restriction that conflicts with this profile. Confirm final eligibility with the organiser."
