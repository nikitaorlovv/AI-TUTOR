import random
from utils.database import Database


class TestSystem:
    def __init__(self):
        self.db = Database()

    def generate_test_questions(self, subject, num_questions=5):
        """Генерация тестовых вопросов по предмету"""
        # Получаем темы по предмету из базы данных
        topics = self._get_subject_topics(subject)

        questions = []
        for topic in random.sample(topics, min(num_questions, len(topics))):
            questions.append({
                'topic': topic,
                'text': self._generate_question_text(topic),
                'options': self._generate_options(topic),
                'correct_option': random.randint(0, 3)
            })
        return questions

    def _get_subject_topics(self, subject):
        """Получаем темы по предмету из учебной программы"""
        # В реальном проекте можно получать из базы данных
        # Здесь упрощенная версия
        curriculum = {
            "Математика": ["Алгебра", "Геометрия", "Тригонометрия"],
            "Русский язык": ["Орфография", "Пунктуация", "Синтаксис"]
        }
        return curriculum.get(subject, [])

    def _generate_question_text(self, topic):
        """Генерация текста вопроса"""
        question_types = [
            f"Что из перечисленного относится к теме '{topic}'?",
            f"Какое утверждение о '{topic}' верно?",
            f"Что является характеристикой '{topic}'?"
        ]
        return random.choice(question_types)

    def _generate_options(self, topic):
        """Генерация вариантов ответов"""
        options = [
            f"Правильный вариант по теме {topic}",
            f"Частично правильный вариант",
            f"Неправильный вариант",
            f"Совсем неверный вариант"
        ]
        random.shuffle(options)
        return options

    def calculate_score(self, form_data):
        """Расчет общего балла за тест"""
        correct_answers = 0
        total_questions = 0

        for key, value in form_data.items():
            if key.startswith('q_'):
                question_id = key.split('_')[1]
                correct_option = int(form_data.get(f'correct_{question_id}', -1))
                if int(value) == correct_option:
                    correct_answers += 1
                total_questions += 1

        return (correct_answers / total_questions) * 100 if total_questions > 0 else 0

    def get_topic_scores(self, form_data):
        """Расчет баллов по темам"""
        topic_scores = {}

        for key, value in form_data.items():
            if key.startswith('topic_'):
                topic = key.split('_')[1]
                is_correct = int(value) == int(form_data.get(f'correct_{key.split("_")[2]}', -1))

                if topic not in topic_scores:
                    topic_scores[topic] = {'correct': 0, 'total': 0}

                topic_scores[topic]['total'] += 1
                if is_correct:
                    topic_scores[topic]['correct'] += 1

        # Преобразуем в проценты
        return {topic: (data['correct'] / data['total']) * 100
                for topic, data in topic_scores.items()}