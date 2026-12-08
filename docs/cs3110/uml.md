# UML Suite

These Mermaid diagrams are a source-controlled, implementation-oriented UML-style suite. They describe the repository architecture and should be checked against any modeling notation mandated by the official course template.

## Use-case view

```mermaid
flowchart LR
    Student([Student])
    Student --> UC1((Complete intake))
    Student --> UC2((View recommendations))
    Student --> UC3((Save/manage plans))
    Student --> UC4((Review summary))
    Student --> UC5((Clear local data))
    Adviser([Guidance adviser])
    Adviser -.-> UC2
```

The guidance adviser is a contextual stakeholder, not an authenticated application role.

## Class view

```mermaid
classDiagram
    class PathAIController {
      +initialize()
      +set_preferences(**kwargs)
      +set_trait(key, value)
      +set_skill(key, value)
      +submit()
      +save_assessment_with_results(alias, notes, results)
      +undo_last_action()
      +clear_my_data()
    }
    class DatasetRepository {
      +colleges()
      +degrees()
      +skills_for(college_ids)
      +offerings_for(degree)
      +enrich_offerings(offerings)
    }
    class MatchingEngine {
      <<abstract>>
      +cluster_scores(traits)*
      +recommend(traits, preferences, skills, top_n, college_k)
    }
    class JsonDecisionTreeEngine {
      +cluster_scores(traits)
    }
    class RuleBasedEngine {
      +cluster_scores(traits)
    }
    class SQLiteStorageRepository {
      +save_answers(answers)
      +load_answers()
      +save_results(results)
      +search_assessments(query, status)
      +transition_assessment_status(id, status)
      +undo_last_action()
      +clear()
    }
    class IntakeAnswers
    class Preferences
    class TraitProfile
    class SkillProfile
    class Recommendation
    class HEI
    class College
    class Degree
    class Offering

    PathAIController --> DatasetRepository
    PathAIController --> MatchingEngine
    PathAIController --> SQLiteStorageRepository
    PathAIController --> IntakeAnswers
    MatchingEngine <|-- JsonDecisionTreeEngine
    MatchingEngine <|-- RuleBasedEngine
    MatchingEngine --> DatasetRepository
    IntakeAnswers *-- Preferences
    IntakeAnswers *-- TraitProfile
    IntakeAnswers *-- SkillProfile
    DatasetRepository --> HEI
    DatasetRepository --> College
    DatasetRepository --> Degree
    DatasetRepository --> Offering
    MatchingEngine --> Recommendation
```

## Intake and recommendation activity

```mermaid
flowchart TD
    Start([Start]) --> Pref[Enter preferences]
    Pref --> Traits[Rate 18 trait items]
    Traits --> Clusters[Show ranked clusters]
    Clusters --> Skills{Relevant skills to rate?}
    Skills -->|Yes| SkillRate[Rate available follow-up skills]
    Skills -->|No| Submit
    SkillRate --> Submit[Submit assessment]
    Submit --> ClusterMatch[Select top clusters]
    ClusterMatch --> DegreeFit[Score degrees by skills or traits]
    DegreeFit --> PreferenceAdjust[Apply soft preference adjustments]
    PreferenceAdjust --> Rank[Rank and explain results]
    Rank --> View([View programs and offerings])
```

## Submit sequence

```mermaid
sequenceDiagram
    actor Student
    participant UI as Flet view
    participant C as PathAIController
    participant E as MatchingEngine
    participant D as DatasetRepository
    participant DB as SQLiteStorageRepository
    Student->>UI: Submit intake
    UI->>C: submit()
    C->>E: recommend(traits, preferences, skills)
    E->>D: Read clusters/degrees/offerings/HEIs
    D-->>E: Domain records
    E-->>C: Ranked Recommendation payloads
    C->>DB: Persist answers and results
    C-->>UI: Recommendation payloads
    UI-->>Student: Render ranked results
```

## Assessment workflow state

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Completed
    Completed --> Reviewed
    Reviewed --> Archived
    Draft --> Draft: Edit
    Completed --> Completed: Edit
    Reviewed --> Reviewed: Edit
    Archived --> Archived: View
    Draft --> Draft: Undo supported deletion/status action
    Completed --> Completed: Undo supported deletion/status action
    Reviewed --> Reviewed: Undo supported deletion/status action
```

The primary status transitions are forward-only in the repository. Undo applies only to supported persisted delete/status actions; it is not a general reverse transition mechanism.
