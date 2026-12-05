# Telegram тестінің ER-диаграммасы

Диаграмма Docker-дағы `bot-state` томында сақталатын `quiz.sqlite3` дерекқорын көрсетеді. Telegram оқушысы ID арқылы тіркеледі. Әр тапсырылған тест үшін жеке әрекет сақталады. Баға дұрыс жауаптар санынан есептеледі.

```mermaid
erDiagram
    STUDENT ||--o{ ATTEMPT : "тапсырады"
    QUIZ ||--o{ ATTEMPT : "қабылдайды"
    QUIZ ||--|{ QUESTION : "қамтиды"
    QUESTION ||--|{ CHOICE : "нұсқалары"
    ATTEMPT ||--o{ ANSWER : "сақтайды"
    CHOICE ||--o{ ANSWER : "таңдалады"

    STUDENT {
        int telegram_id PK
    }
    QUIZ {
        int id PK
        string title
    }
    QUESTION {
        int id PK
        int quiz_id FK
        string prompt
    }
    CHOICE {
        int question_id PK, FK
        int number PK
        string label
        boolean is_correct
    }
    ATTEMPT {
        int id PK
        int student_id FK
        int quiz_id FK
        datetime completed_at
    }
    ANSWER {
        int attempt_id PK, FK
        int question_id PK, FK
        int choice_number FK
    }
```

`ANSWER` кестесіндегі `question_id` пен `choice_number` бірге таңдалған жауап нұсқасын көрсетеді. Nextcloud-дағы әкімші, мұғалім және оқушы аккаунттары бөлек сақталады.
