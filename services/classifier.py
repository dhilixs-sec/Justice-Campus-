"""Bilingual (English + Tamil) AI-assisted complaint category and priority suggestion engine.

Runs deterministically and privately on-server so confidential student descriptions
never leave campus infrastructure.
"""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

CATEGORY_SIGNALS: Dict[str, List[Tuple[str, float]]] = {
    "Bullying": [
        ("ragging", 4.0), ("bully", 3.5), ("bullying", 3.5), ("intimidat", 3.0),
        ("threaten", 3.2), ("humiliat", 2.8), ("teasing", 2.5), ("senior", 1.8),
        ("mocking", 2.2), ("cyberbully", 3.8), ("group chat", 1.6), ("extort", 3.2),
        ("forced to", 2.6), ("beating", 3.5), ("pushing", 2.4), ("shoving", 2.5),
        ("கேலி", 3.2), ("மிரட்ட", 3.5), ("கொடுமை", 3.0), ("ராக்கிங்", 4.0),
        ("அச்சுறுத்த", 3.3), ("அவமான", 2.8),
    ],
    "Harassment": [
        ("harass", 4.0), ("stalk", 3.6), ("unwanted", 2.6), ("inappropriate", 2.8),
        ("touch", 2.5), ("comment", 1.5), ("abuse", 3.2), ("assault", 4.0),
        ("blackmail", 3.8), ("sexual", 4.0), ("verbal abuse", 3.5), ("eve teasing", 3.8),
        ("unsafe", 2.0), ("consent", 2.8), ("molest", 4.0), ("lewd", 3.5),
        ("துன்புறுத்த", 4.0), ("தொல்லை", 3.2), ("தவறான நடத்தை", 3.6),
        ("பின்தொடர்", 3.5), ("வன்முறை", 3.5),
    ],
    "Discrimination": [
        ("discriminat", 4.0), ("caste", 3.8), ("bias", 3.0), ("biased", 3.0),
        ("racism", 4.0), ("gender", 2.6), ("religion", 3.2), ("language", 2.0),
        ("disability", 3.2), ("unfair treatment", 3.0), ("exclude", 2.6), ("excluded", 2.6),
        ("prejudice", 3.4), ("partiality", 3.0), ("minority", 2.6), ("quota", 2.2),
        ("பாகுபாடு", 4.0), ("ஜாதி", 3.8), ("மதம்", 3.2), ("பாலினம்", 2.8),
        ("ஒருதலைப்பட்ச", 3.2), ("ஒதுக்க", 2.8),
    ],
    "Academic Issues": [
        ("exam", 3.0), ("marks", 3.2), ("grade", 3.2), ("grading", 3.4),
        ("attendance", 3.2), ("syllabus", 3.0), ("professor", 2.2), ("lecturer", 2.4),
        ("faculty", 2.0), ("assignment", 2.8), ("internal", 2.6), ("revaluation", 3.5),
        ("timetable", 2.6), ("hall ticket", 3.5), ("project", 2.0), ("thesis", 2.8),
        ("lab manual", 2.5), ("scholarship", 2.6), ("result", 2.2), ("course", 2.0),
        ("தேர்வு", 3.2), ("மதிப்பெண்", 3.4), ("வருகைப்பதிவு", 3.2), ("பாடத்திட்டம்", 3.0),
        ("பேராசிரியர்", 2.4), ("வகுப்பு", 2.2),
    ],
    "Hostel Issues": [
        ("hostel", 4.0), ("dorm", 3.6), ("roommate", 3.4), ("warden", 3.5),
        ("mess", 3.4), ("food quality", 3.6), ("hygiene", 2.8), ("curfew", 3.0),
        ("laundry", 2.8), ("room", 2.0), ("bed", 2.2), ("bunk", 2.4),
        ("cockroach", 3.0), ("mosquito", 2.6), ("outpass", 3.4), ("hot water", 3.0),
        ("விடுதி", 4.0), ("உணவு", 3.2), ("அறை", 2.4), ("வார்டன்", 3.6),
        ("மெஸ்", 3.4), ("சுகாதாரம்", 2.8),
    ],
    "Campus Facilities": [
        ("wifi", 3.6), ("wi-fi", 3.6), ("internet", 3.2), ("classroom", 2.6),
        ("water", 2.6), ("drinking water", 3.4), ("toilet", 3.5), ("washroom", 3.5),
        ("restroom", 3.5), ("electricity", 3.2), ("power cut", 3.4), ("projector", 3.2),
        ("ac ", 2.6), ("fan", 2.5), ("light", 2.4), ("broken", 2.6), ("bench", 2.8),
        ("library", 2.8), ("canteen", 2.6), ("bus", 3.0), ("transport", 3.0),
        ("parking", 3.0), ("elevator", 3.2), ("lift", 2.8), ("lab equipment", 3.0),
        ("cctv", 2.8), ("streetlight", 3.2), ("sanitation", 3.2), ("drainage", 3.2),
        ("தண்ணீர்", 3.2), ("கழிப்பறை", 3.5), ("மின்சாரம்", 3.4), ("பேருந்து", 3.0),
        ("நூலகம்", 2.8), ("இணையம்", 3.2), ("வகுப்பறை", 2.6), ("உடைந்து", 2.8),
    ],
    "Other Issues": [
        ("id card", 2.5), ("parking fine", 2.2), ("club", 2.0), ("event", 2.0),
        ("certificate", 2.4), ("general", 1.5), ("suggestion", 2.0), ("feedback", 1.8),
        ("மற்றவை", 2.5), ("சான்றிதழ்", 2.4), ("பொது", 1.5),
    ],
}

CRITICAL_TERMS = {
    "assault", "weapon", "suicide", "self-harm", "self harm", "threaten", "ragging",
    "blackmail", "sexual", "molest", "unsafe", "emergency", "life threat", "stalk",
    "மிரட்ட", "வன்முறை", "ராக்கிங்", "அச்சுறுத்த",
}
HIGH_TERMS = {
    "harass", "bully", "discriminat", "caste", "food poisoning", "electric shock",
    "severe", "urgent", "repeated", "daily", "no water", "power cut", "broken glass",
    "துன்புறுத்த", "பாகுபாடு", "அவசர", "கடுமை",
}

CATEGORY_TO_DEPT_CODE = {
    "Bullying": "ANTI_RAGGING",
    "Harassment": "ICC",
    "Discrimination": "EO_CELL",
    "Academic Issues": "ACADEMIC",
    "Hostel Issues": "HOSTEL",
    "Campus Facilities": "FACILITIES",
    "Other Issues": "GENERAL",
}


def suggest_category_and_priority(title: str, description: str) -> dict:
    combined = f"{title} {description}".lower()
    combined = re.sub(r"\s+", " ", combined).strip()

    if len(combined) < 4:
        return {
            "suggested_category": "Other Issues",
            "confidence": 0.0,
            "suggested_priority": "Medium",
            "recommended_dept_code": "GENERAL",
            "matched_keywords": [],
            "alternatives": [],
        }

    scores: Dict[str, float] = {}
    matched_by_cat: Dict[str, List[str]] = {}

    for category, signals in CATEGORY_SIGNALS.items():
        score = 0.0
        hits: List[str] = []
        for phrase, weight in signals:
            if phrase in combined:
                score += weight
                hits.append(phrase.strip())
        scores[category] = score
        matched_by_cat[category] = hits

    ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)
    best_cat, best_score = ranked[0]
    total_score = sum(s for _, s in ranked if s > 0)

    if best_score <= 0:
        best_cat = "Other Issues"
        confidence = 0.35
    else:
        ratio = best_score / total_score if total_score else 0.5
        strength = min(best_score / 8.0, 1.0)
        confidence = round(min(0.97, max(0.42, 0.45 * ratio + 0.55 * strength)), 2)

    if any(term in combined for term in CRITICAL_TERMS) or best_cat in {"Harassment"} and best_score >= 3.5:
        priority = "Critical"
    elif any(term in combined for term in HIGH_TERMS) or best_cat in {"Bullying", "Discrimination"}:
        priority = "High"
    elif best_cat in {"Academic Issues", "Hostel Issues"}:
        priority = "Medium"
    else:
        priority = "Medium" if best_score >= 4.0 else "Low"

    alternatives = [
        {"category": cat, "score": round(sc, 1)}
        for cat, sc in ranked[1:3]
        if sc > 0
    ]

    return {
        "suggested_category": best_cat,
        "confidence": confidence,
        "suggested_priority": priority,
        "recommended_dept_code": CATEGORY_TO_DEPT_CODE.get(best_cat, "GENERAL"),
        "matched_keywords": matched_by_cat.get(best_cat, [])[:5],
        "alternatives": alternatives,
    }
