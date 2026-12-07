import pytest

from app.controller.pathai_controller import PathAIController
from app.model.dataset_repository import DatasetRepository
from app.model.entities import Preferences, SkillProfile, TraitProfile
from app.model.matching_engine import RuleBasedEngine


def test_triple_layer_inputs_influence_recommendation_scores():
    dataset = DatasetRepository()
    engine = RuleBasedEngine(dataset)
    traits = TraitProfile()
    preferences = Preferences()
    top_n = len(dataset.degrees())
    college_k = len(dataset.colleges())

    baseline = engine.recommend(
        traits, preferences, top_n=top_n, college_k=college_k
    )
    traits.set("analytical", 5)
    trait_scored = engine.recommend(
        traits, preferences, top_n=top_n, college_k=college_k
    )
    skills = SkillProfile({skill.id: 5 for skill in dataset.skills()})
    skill_scored = engine.recommend(
        traits, preferences, skills=skills, top_n=top_n, college_k=college_k
    )

    baseline_pct = {item.degree.id: item.match_pct for item in baseline}
    trait_pct = {item.degree.id: item.match_pct for item in trait_scored}
    skill_pct = {item.degree.id: item.match_pct for item in skill_scored}
    assert any(baseline_pct[key] != trait_pct[key] for key in baseline_pct)
    assert any(trait_pct[key] != skill_pct[key] for key in trait_pct)
    assert any(item.fit_basis == "skills" for item in skill_scored)

    location = baseline[0].offerings[0]["hei"]["municipality"]
    preference_scored = engine.recommend(
        traits,
        Preferences(location=location),
        skills=skills,
        top_n=top_n,
        college_k=college_k,
    )
    preference_by_id = {item.degree.id: item for item in preference_scored}
    for item in skill_scored:
        assert preference_by_id[item.degree.id].match_pct == item.match_pct
    assert any(
        preference_by_id[item.degree.id].rank_score != item.rank_score
        for item in skill_scored
    )


def test_ra_10931_preference_boosts_tuition_free_campus_rankings():
    dataset = DatasetRepository()
    engine = RuleBasedEngine(dataset)
    traits = TraitProfile()
    options = {
        "top_n": len(dataset.degrees()),
        "college_k": len(dataset.colleges()),
    }

    standard = engine.recommend(traits, Preferences(), **options)
    tuition_free = engine.recommend(
        traits, Preferences(prefers_tuition_free=True), **options
    )
    standard_by_id = {item.degree.id: item for item in standard}
    tuition_free_by_id = {item.degree.id: item for item in tuition_free}
    free_campus_ids = {
        program_id
        for program_id, item in standard_by_id.items()
        if any(
            not offering["hei"]["requires_tuition"]
            for offering in item.offerings
        )
    }
    tuition_required_ids = {
        program_id
        for program_id, item in standard_by_id.items()
        if item.offerings
        and all(
            offering["hei"]["requires_tuition"] for offering in item.offerings
        )
    }

    assert free_campus_ids
    assert tuition_required_ids
    for program_id in free_campus_ids:
        assert tuition_free_by_id[program_id].rank_score == pytest.approx(
            standard_by_id[program_id].rank_score + 0.05
        )
    for program_id in tuition_required_ids:
        assert (
            tuition_free_by_id[program_id].rank_score
            == standard_by_id[program_id].rank_score
        )
    assert all(
        tuition_free_by_id[program_id].match_pct == standard_by_id[program_id].match_pct
        for program_id in standard_by_id
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("strand", "HUMSS"),
        ("grade_band", "Grade 12"),
        ("gender", "Synthetic value"),
    ],
)
async def test_student_profile_fields_do_not_change_match_percentages(
    storage_repository, field, value
):
    controller = PathAIController(storage_repository)
    await controller.initialize()
    baseline = await controller.submit()
    baseline_percentages = {
        item["degree"]["id"]: item["match_pct"] for item in baseline
    }

    await controller.set_profile(**{field: value})
    updated = await controller.submit()

    assert {
        item["degree"]["id"]: item["match_pct"] for item in updated
    } == baseline_percentages
