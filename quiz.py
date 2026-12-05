import re
import sqlite3


QUESTIONS = (
    ("Docker контейнері неден іске қосылады?", ("Docker образынан", "DNS жазбасынан", "Git тармағынан")),
    ("Nextcloud бұл жобада не үшін қолданылады?", ("Кодты компиляциялау үшін", "Оқу файлдарын сақтау және бөлісу үшін", "DNS сұрауларын өңдеу үшін")),
    ("Docker volume не үшін керек?", ("Бот токенін шығару үшін", "Контейнерге IP беру үшін", "Контейнер қайта жасалғанда деректерді сақтау үшін")),
)
CORRECT_OPTIONS = (1, 2, 3)

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE IF NOT EXISTS student (
    telegram_id INTEGER PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS quiz (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS question (
    id INTEGER PRIMARY KEY,
    quiz_id INTEGER NOT NULL REFERENCES quiz(id),
    prompt TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS choice (
    question_id INTEGER NOT NULL REFERENCES question(id),
    number INTEGER NOT NULL,
    label TEXT NOT NULL,
    is_correct INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
    PRIMARY KEY (question_id, number)
);
CREATE TABLE IF NOT EXISTS attempt (
    id INTEGER PRIMARY KEY,
    student_id INTEGER NOT NULL REFERENCES student(telegram_id),
    quiz_id INTEGER NOT NULL REFERENCES quiz(id),
    completed_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS active_attempt ON attempt(student_id, quiz_id)
WHERE completed_at IS NULL;
CREATE TABLE IF NOT EXISTS answer (
    attempt_id INTEGER NOT NULL REFERENCES attempt(id),
    question_id INTEGER NOT NULL,
    choice_number INTEGER NOT NULL,
    PRIMARY KEY (attempt_id, question_id),
    FOREIGN KEY (question_id, choice_number) REFERENCES choice(question_id, number)
);
"""


class QuizBot:
    def __init__(self, database, telegram, teacher_chat_id=None):
        self.db = sqlite3.connect(database)
        self.telegram = telegram
        self.teacher_chat_id = teacher_chat_id
        self.db.executescript(SCHEMA)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO quiz VALUES (1, 'Бұлттық технологиялар')")
            for question_id, (prompt, choices) in enumerate(QUESTIONS, 1):
                self.db.execute("INSERT OR IGNORE INTO question VALUES (?, 1, ?)", (question_id, prompt))
                self.db.executemany("INSERT OR IGNORE INTO choice VALUES (?, ?, ?, ?)", [
                    (question_id, number, label, int(number == CORRECT_OPTIONS[question_id - 1]))
                    for number, label in enumerate(choices, 1)
                ])

    def next_question(self, attempt):
        return self.db.execute("""
            SELECT q.id, q.prompt FROM question q
            JOIN attempt a ON a.quiz_id = q.quiz_id
            WHERE a.id = ? AND NOT EXISTS (
                SELECT 1 FROM answer WHERE attempt_id = a.id AND question_id = q.id
            )
            ORDER BY q.id LIMIT 1
        """, (attempt,)).fetchone()

    def score(self, attempt):
        correct, total = self.db.execute("""
            SELECT COALESCE(SUM(c.is_correct), 0), COUNT(*)
            FROM answer a JOIN choice c ON (a.question_id, a.choice_number) = (c.question_id, c.number)
            WHERE a.attempt_id = ?
        """, (attempt,)).fetchone()
        return f"Тест тапсырылды. Нәтиже: {correct}/{total}."

    def show_attempt(self, student, attempt, message_id=None):
        question = self.next_question(attempt)
        payload = {"chat_id": student}
        if question is None:
            payload.update(text=self.score(attempt), reply_markup={"inline_keyboard": []})
        else:
            question_id, prompt = question
            choices = self.db.execute(
                "SELECT number, label FROM choice WHERE question_id = ? ORDER BY number", (question_id,)
            ).fetchall()
            payload.update(text=prompt, reply_markup={"inline_keyboard": [
                [{"text": label, "callback_data": f"q:{attempt}:{question_id}:{number}"}]
                for number, label in choices
            ]})
        if message_id is None:
            self.telegram("sendMessage", **payload)
        else:
            self.telegram("editMessageText", message_id=message_id, **payload)

    def handle(self, update):
        if "callback_query" in update:
            self.answer(update["callback_query"])
            return
        message = update.get("message", {})
        chat = message.get("chat", {})
        if chat.get("type") != "private":
            return
        student = chat["id"]
        command = message.get("text", "").split("@", 1)[0].strip()
        if command == "/start":
            self.telegram("sendMessage", chat_id=student,
                          text="/test — тестті бастау немесе жалғастыру. /result — соңғы нәтиже.")
        elif command == "/test":
            with self.db:
                self.db.execute("INSERT OR IGNORE INTO student VALUES (?)", (student,))
                self.db.execute("INSERT OR IGNORE INTO attempt (student_id, quiz_id) VALUES (?, 1)", (student,))
                attempt, = self.db.execute(
                    "SELECT id FROM attempt WHERE student_id = ? AND quiz_id = 1 AND completed_at IS NULL",
                    (student,),
                ).fetchone()
            self.show_attempt(student, attempt)
        elif command == "/results" and str(student) == self.teacher_chat_id:
            attempts = self.db.execute("""
                SELECT student_id, id FROM attempt WHERE completed_at IS NOT NULL
                ORDER BY id DESC LIMIT 10
            """).fetchall()
            text = "\n".join(f"{student_id}: {self.score(attempt)}" for student_id, attempt in attempts)
            self.telegram("sendMessage", chat_id=student, text=text or "Тапсырылған тест жоқ.")
        elif command == "/result":
            latest = self.db.execute("""
                SELECT id FROM attempt WHERE student_id = ? AND completed_at IS NOT NULL
                ORDER BY id DESC LIMIT 1
            """, (student,)).fetchone()
            text = self.score(latest[0]) if latest else "Тапсырылған тест жоқ. /test командасын басыңыз."
            self.telegram("sendMessage", chat_id=student, text=text)

    def answer(self, callback):
        match = re.fullmatch(r"q:(\d+):(\d+):(\d+)", callback.get("data", ""))
        message = callback.get("message", {})
        chat = message.get("chat", {})
        student = callback["from"]["id"]
        if not match or chat.get("type") != "private" or chat.get("id") != student:
            self.telegram("answerCallbackQuery", callback_query_id=callback["id"])
            return
        attempt, question, choice = map(int, match.groups())
        active = self.db.execute(
            "SELECT id FROM attempt WHERE id = ? AND student_id = ? AND completed_at IS NULL",
            (attempt, student),
        ).fetchone()
        current = self.next_question(attempt) if active else None
        valid = current and current[0] == question and self.db.execute(
            "SELECT 1 FROM choice WHERE question_id = ? AND number = ?", (question, choice)
        ).fetchone()
        if not valid:
            self.telegram("answerCallbackQuery", callback_query_id=callback["id"],
                          text="Бұл сұрақ жабық. Жалғастыру үшін /test командасын басыңыз.")
            return
        with self.db:
            self.db.execute("INSERT INTO answer VALUES (?, ?, ?)", (attempt, question, choice))
            if self.next_question(attempt) is None:
                self.db.execute("UPDATE attempt SET completed_at = CURRENT_TIMESTAMP WHERE id = ?", (attempt,))
        self.telegram("answerCallbackQuery", callback_query_id=callback["id"])
        self.show_attempt(student, attempt, message["message_id"])
