import re
from dataclasses import dataclass

from app.core.config import settings
from app.modules.discovery.schemas import CompatibilityBreakdown

STOPWORDS = {
    "the", "and", "for", "with", "from", "into", "that", "this", "learn", "study",
    "master", "prepare", "build", "get", "good", "better", "exam", "exams",
}


def _keywords(texts: list[str]) -> set[str]:
    words: set[str] = set()
    for text in texts:
        for token in re.findall(r"[a-zA-Z0-9+#]{3,}", text.lower()):
            if token not in STOPWORDS:
                words.add(token)
    return words


@dataclass
class PeerSnapshot:
    branch: str | None
    learn_skills: dict[str, str]     # slug -> name
    teach_skills: dict[str, str]     # slug -> name
    interest_skills: dict[str, str]  # slug -> name
    goal_skill_slugs: set[str]
    goal_texts: list[str]
    availability_days: set[str]
    availability_slots: set[str]


def compute_compatibility(me: PeerSnapshot, candidate: PeerSnapshot) -> CompatibilityBreakdown:
    """Compute a deterministic, explainable weighted compatibility score (0–100)."""
    w_tl = max(0.0, settings.rec_weight_teach_learn)
    w_sh = max(0.0, settings.rec_weight_shared_skills)
    w_go = max(0.0, settings.rec_weight_goals)
    w_av = max(0.0, settings.rec_weight_availability)
    w_br = max(0.0, settings.rec_weight_branch)
    total_w = w_tl + w_sh + w_go + w_av + w_br
    if total_w <= 0:
        total_w = 1.0

    # 1. Complementary teach/learn match
    teach_for_you_slugs = sorted(set(me.learn_skills) & set(candidate.teach_skills))
    learn_from_you_slugs = sorted(set(me.teach_skills) & set(candidate.learn_skills))
    teach_for_you = [candidate.teach_skills[s] for s in teach_for_you_slugs]
    learn_from_you = [me.teach_skills[s] for s in learn_from_you_slugs]

    if teach_for_you_slugs and learn_from_you_slugs:
        tl_ratio = 1.0
    elif teach_for_you_slugs or learn_from_you_slugs:
        matched = len(teach_for_you_slugs) + len(learn_from_you_slugs)
        tl_ratio = min(0.85, 0.45 + 0.15 * matched)
    else:
        tl_ratio = 0.0

    # 2. Shared learn/interest skills
    my_all = {**me.learn_skills, **me.interest_skills}
    cand_all = {**candidate.learn_skills, **candidate.interest_skills}
    shared_slugs = sorted(set(my_all) & set(cand_all))
    shared_skills = [my_all[s] for s in shared_slugs]
    union_size = len(set(my_all) | set(cand_all))
    shared_ratio = (len(shared_slugs) / union_size) if union_size > 0 else 0.0

    # 3. Learning goals alignment (target skills + keyword overlap)
    shared_goal_skills = me.goal_skill_slugs & candidate.goal_skill_slugs
    my_kw = _keywords(me.goal_texts)
    cand_kw = _keywords(candidate.goal_texts)
    kw_overlap = my_kw & cand_kw
    if shared_goal_skills:
        goal_ratio = min(1.0, 0.6 + 0.2 * len(shared_goal_skills))
    elif my_kw and cand_kw:
        goal_ratio = min(1.0, len(kw_overlap) / max(1, min(len(my_kw), len(cand_kw))))
    else:
        goal_ratio = 0.0

    # 4. Availability overlap
    overlap_days = sorted(me.availability_days & candidate.availability_days)
    overlap_slots = sorted(me.availability_slots & candidate.availability_slots)
    day_union = len(me.availability_days | candidate.availability_days)
    slot_union = len(me.availability_slots | candidate.availability_slots)
    day_ratio = (len(overlap_days) / day_union) if day_union > 0 else 0.0
    slot_ratio = (len(overlap_slots) / slot_union) if slot_union > 0 else 0.0
    avail_ratio = (day_ratio * 0.6 + slot_ratio * 0.4) if (day_union or slot_union) else 0.0

    # 5. Branch compatibility
    branch_match = bool(
        me.branch and candidate.branch and me.branch.strip().lower() == candidate.branch.strip().lower()
    )
    branch_ratio = 1.0 if branch_match else 0.0

    tl_pts = round((tl_ratio * w_tl / total_w) * 100, 1)
    sh_pts = round((shared_ratio * w_sh / total_w) * 100, 1)
    go_pts = round((goal_ratio * w_go / total_w) * 100, 1)
    av_pts = round((avail_ratio * w_av / total_w) * 100, 1)
    br_pts = round((branch_ratio * w_br / total_w) * 100, 1)
    total_score = round(min(100.0, tl_pts + sh_pts + go_pts + av_pts + br_pts), 1)

    reasons: list[str] = []
    if teach_for_you:
        reasons.append(f"Can teach you: {', '.join(teach_for_you[:3])}")
    if learn_from_you:
        reasons.append(f"Wants to learn from you: {', '.join(learn_from_you[:3])}")
    if shared_skills:
        reasons.append(f"Shared interests: {', '.join(shared_skills[:3])}")
    if shared_goal_skills or kw_overlap:
        reasons.append("Aligned learning goals")
    if overlap_days:
        reasons.append(f"Available together on: {', '.join(d.title() for d in overlap_days[:4])}")
    if branch_match and candidate.branch:
        reasons.append(f"Same branch: {candidate.branch}")
    if not reasons:
        reasons.append("Open to peer connections — add more skills or goals for better matches")

    return CompatibilityBreakdown(
        total_score=total_score,
        teach_learn_score=tl_pts,
        shared_skills_score=sh_pts,
        goals_score=go_pts,
        availability_score=av_pts,
        branch_score=br_pts,
        reasons=reasons,
        matched_teach_for_you=teach_for_you,
        matched_learn_from_you=learn_from_you,
        shared_skills=shared_skills,
        overlapping_days=overlap_days,
        overlapping_slots=overlap_slots,
    )
