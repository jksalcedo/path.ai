from dataclasses import replace

import pytest

from app.model.dataset_repository import DatasetRepository
from app.model.entities import Preferences, SkillProfile, TRAIT_KEYS, TraitProfile
from app.model.matching_engine import RuleBasedEngine


def test_dataset_degree_and_offering_references_resolve():
    dataset = DatasetRepository()
    college_ids = {college.id for college in dataset.colleges()}
    hei_ids = {hei.id for hei in dataset.heis()}

    assert dataset.degrees()
    assert all(degree.college_id in college_ids for degree in dataset.degrees())
    assert all(
        {offering.hei_id for offering in dataset.offerings_for(degree)} <= hei_ids
        for degree in dataset.degrees()
    )


def test_recommendations_are_ranked_and_limited_to_program_offerings():
    dataset = DatasetRepository()
    engine = RuleBasedEngine(dataset)

    recommendations = engine.recommend(
        TraitProfile(), Preferences(), top_n=5
    )

    assert len(recommendations) == 5
    assert [item.rank_score for item in recommendations] == sorted(
        (item.rank_score for item in recommendations), reverse=True
    )
    assert all(item.offerings for item in recommendations)
    assert all(
        item.degree.college_id == item.college.id for item in recommendations
    )


def test_recommendations_use_answered_skills_when_available(monkeypatch):
    dataset = DatasetRepository()
    engine = RuleBasedEngine(dataset)
    cluster_scores = engine.cluster_scores(TraitProfile().values)
    top_college_ids = set(
        sorted(cluster_scores, key=cluster_scores.get, reverse=True)[:3]
    )
    degree = next(
        degree
        for degree in dataset.degrees()
        if degree.college_id in top_college_ids and dataset.offerings_for(degree)
    )
    skill = next(
        skill for skill in dataset.skills() if skill.college_id == degree.college_id
    )
    weighted_degree = replace(degree, skill_weights={skill.id: 3})
    monkeypatch.setattr(dataset, "degrees", lambda: [weighted_degree])
    skills = SkillProfile({skill.id: 5})

    recommendations = engine.recommend(
        TraitProfile(), Preferences(), skills=skills, top_n=5
    )

    assert len(recommendations) == 1
    assert recommendations[0].fit_basis == "skills"


@pytest.mark.parametrize(
    ("value", "expected"),
    [(0, 1), (3, 3), (6, 5)],
)
def test_trait_values_are_clamped(value, expected):
    profile = TraitProfile()

    profile.set(TRAIT_KEYS[0], value)

    assert profile.values[TRAIT_KEYS[0]] == expected


def test_trait_profile_rejects_unknown_traits():
    with pytest.raises(ValueError, match="Unknown trait"):
        TraitProfile().set("unknown", 3)
