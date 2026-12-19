import random
import json
import os
from transformers import pipeline
from sentence_transformers import SentenceTransformer
import numpy as np

# Отключаем предупреждения о symlinks в Windows
os.environ['HF_HUB_DISABLE_SYMLINKS_WARNING'] = '1'


class ContentGenerator:
    def __init__(self):
        # Инициализация русскоязычных моделей
        self.nlp = pipeline(
            "question-answering",
            model="DeepPavlov/rubert-base-cased",
            tokenizer="DeepPavlov/rubert-base-cased"
        )

        self.similarity_model = SentenceTransformer(
            'sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2'
        )

        # Генератор текста на русском
        self.text_generator = pipeline(
            "text-generation",
            model="sberbank-ai/rugpt3large_based_on_gpt2"
        )

        # Загрузка учебных материалов
        with open('data/russian_curriculum.json', 'r', encoding='utf-8') as f:
            self.curriculum = json.load(f)

    def generate_assessment(self, grade):
        """Генерация тестовых вопросов для оценки знаний"""
        questions = []
        grade_str = str(grade)

        if grade_str not in self.curriculum:
            raise ValueError(f"Учебная программа для {grade} класса не найдена")

        subjects = self.curriculum[grade_str].keys()

        for subject in subjects:
            topics = random.sample(
                self.curriculum[grade_str][subject],
                min(3, len(self.curriculum[grade_str][subject])))

            for topic in topics:
                question = {
                    'subject': subject,
                    'topic': topic,
                    'text': self._generate_question_text(subject, topic),
                    'options': self._generate_options(topic),
                    'correct_option': random.randint(0, 3)
                }
            questions.append(question)

        return questions

    def _generate_question_text(self, subject, topic):
        """Генерация текста вопроса с использованием русской модели"""
        prompt = f"Сгенерируй вопрос по теме '{topic}' из предмета '{subject}' для школьника"
        generated = self.text_generator(
            prompt,
            max_length=50,
            num_return_sequences=1,
            temperature=0.7
        )
        return generated[0]['generated_text'].replace(prompt, '').strip()

    def _generate_options(self, topic):
        """Генерация вариантов ответов с использованием ИИ"""
        prompt = f"Сгенерируй 4 варианта ответа по теме '{topic}': 1 правильный, 2 частично правильных и 1 неправильный"
        generated = self.text_generator(
            prompt,
            max_length=150,
            temperature=0.8
        )

        # Простая обработка сгенерированного текста
        options = generated[0]['generated_text'].split('\n')[:4]
        options = [opt.strip() for opt in options if opt.strip()]

        # Если модель не сгенерировала достаточно вариантов, используем fallback
        if len(options) < 4:
            options.extend([
                f"Правильный вариант о {topic}",
                f"Частично правильный вариант о {topic}",
                f"Неправильный вариант о {topic}",
                f"Полностью ошибочный вариант о {topic}"
            ])

        random.shuffle(options)
        return options[:4]

    def analyze_answers(self, user_id, answers):
        """Анализ ответов пользователя с использованием эмбеддингов"""
        analysis = {
            'overall_score': 0,
            'subjects': {},
            'weak_topics': [],
            'similar_topics': {}
        }

        correct_answers = 0
        subject_scores = {}

        # Анализ правильности ответов
        for answer in answers:
            subject = answer['subject']
            is_correct = answer['selected'] == answer['correct']

            if subject not in subject_scores:
                subject_scores[subject] = {'correct': 0, 'total': 0}

            subject_scores[subject]['total'] += 1
            if is_correct:
                subject_scores[subject]['correct'] += 1
                correct_answers += 1
            else:
                weak_topic = {
                    'subject': subject,
                    'topic': answer['topic'],
                    'question': answer['text'],
                    'embedding': self._get_topic_embedding(answer['topic'])
                }
                analysis['weak_topics'].append(weak_topic)

        # Анализ похожих тем для рекомендаций
        for weak_topic in analysis['weak_topics']:
            similar = self._find_similar_topics(weak_topic['embedding'])
            analysis['similar_topics'][weak_topic['topic']] = similar

        # Расчет итоговых оценок
        analysis['overall_score'] = correct_answers / len(answers) if len(answers) > 0 else 0
        for subject, scores in subject_scores.items():
            analysis['subjects'][subject] = {
                'score': scores['correct'] / scores['total'] if scores['total'] > 0 else 0,
                'correct': scores['correct'],
                'total': scores['total']
            }

        return analysis

    def _get_topic_embedding(self, topic):
        """Получение эмбеддинга темы"""
        return self.similarity_model.encode(topic)

    def _find_similar_topics(self, embedding, top_n=3):
        """Поиск похожих тем по эмбеддингам"""
        # В реальной реализации здесь будет поиск по базе тем
        # Здесь упрощенная версия
        all_topics = ["Дроби", "Проценты", "Уравнения", "Геометрия"]
        topic_embeddings = [self._get_topic_embedding(t) for t in all_topics]

        similarities = []
        for topic, topic_emb in zip(all_topics, topic_embeddings):
            sim = np.dot(embedding, topic_emb) / (
                    np.linalg.norm(embedding) * np.linalg.norm(topic_emb))
            similarities.append((topic, sim))

        similarities.sort(key=lambda x: x[1], reverse=True)
        return [t[0] for t in similarities[:top_n]]

    def get_recommendations(self, user_id):
        """Получение персонализированных рекомендаций"""
        # В реальной реализации здесь будет анализ из базы данных
        # Здесь упрощенная версия
        return [
            {
                'title': 'Повторите дроби и проценты',
                'description': 'На основе ваших результатов теста мы рекомендуем повторить эту тему',
                'topic': 'Дроби и проценты',
                'priority': 'high',
                'resources': [
                    {'type': 'video', 'url': 'https://example.com/video1'},
                    {'type': 'article', 'url': 'https://example.com/article1'}
                ]
            }
        ]

    def generate_lesson(self, user_id, topic=None):
        """Генерация персонализированного урока с использованием ИИ"""
        if not topic:
            topic = "Дроби"

        # Генерация теории с помощью ИИ
        theory_prompt = f"Объясни тему '{topic}' для школьника простыми словами:"
        theory = self.text_generator(
            theory_prompt,
            max_length=300,
            temperature=0.5
        )[0]['generated_text'].replace(theory_prompt, '').strip()

        # Генерация примера
        example_prompt = f"Приведи понятный пример по теме '{topic}':"
        example = self.text_generator(
            example_prompt,
            max_length=200,
            temperature=0.6
        )[0]['generated_text'].replace(example_prompt, '').strip()

        # Генерация задания
        task_prompt = f"Придумай задание по теме '{topic}' для закрепления материала:"
        task = self.text_generator(
            task_prompt,
            max_length=150,
            temperature=0.7
        )[0]['generated_text'].replace(task_prompt, '').strip()

        return {
            'title': f'Урок по теме: {topic}',
            'content': [
                {
                    'type': 'text',
                    'data': theory
                },
                {
                    'type': 'example',
                    'data': example
                },
                {
                    'type': 'practice',
                    'data': {
                        'question': task,
                        'hint': f"Подсказка: используйте знания по теме '{topic}'"
                    }
                }
            ]
        }