from __future__ import annotations

import re


SPAM_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\bwebinars?\b",
        r"\bcourses?\b",
        r"\bpaid\s+training\b",
        r"\bresume\s+(writing|building|review)\b",
        r"\binterview\s+coaching\b",
        r"\bpromotions?\b",
        r"\breferral\s+(advertisements?|ads?)\b",
        r"\bhiring\s+agency\b",
        r"\bsubscription\s+requests?\b",
        r"\bjoin\s+(our\s+)?premium\b",
        r"\bplacement\s+training\b",
        r"\bmock\s+interviews?\b",
    )
)

JOB_HINT_PATTERNS: tuple[re.Pattern[str], ...] = tuple(
    re.compile(pattern, re.IGNORECASE)
    for pattern in (
        r"\b(hiring|we are hiring|job opening|opening|vacancy|role)\b",
        r"\b(apply|apply here|careers?|job id|jd)\b",
        r"\b(software engineer|backend engineer|java developer|sde)\b",
        r"\b(full[- ]?time|fresher|graduate engineer|associate software)\b",
        r"\b(freshers?|graduates?|2026|2025|2024)\b",
        r"\b(0\s*-\s*1|0\s+to\s+1|0\+?|1\+?)\s*(years?|yrs?|yoe)\b",
        r"\b(off[- ]?campus|walk[- ]?in|campus drive)\b",
        r"\b(developers?|engineers?|backend|java|spring boot|micronaut)\b",
        r"\b(ctc|package|salary|lpa|stipend|compensation)\b",
        r"\b(bangalore|bengaluru|hyderabad|pune|chennai|remote|work from home|wfh|blr|hyd)\b",
        r"\b(apply link|registration link|job link|job description)\b",
    )
)


def normalize_message(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def filter_message(text: str) -> tuple[bool, str]:
    normalized = normalize_message(text)
    if not normalized:
        return False, "empty message"

    for pattern in SPAM_PATTERNS:
        if pattern.search(normalized):
            return False, f"spam keyword: {pattern.pattern}"

    if not any(pattern.search(normalized) for pattern in JOB_HINT_PATTERNS):
        return False, "no job-posting signal"

    return True, "possible job post"
