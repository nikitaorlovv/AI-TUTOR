import sqlite3
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import json
import os
from threading import Lock


class Database:
    _instance = None
    _instance_lock = Lock()
    _connection_lock = Lock()

    def __new__(cls, db_path='ai_tutor.db'):
        with cls._instance_lock:
            if cls._instance is None:
                cls._instance = super(Database, cls).__new__(cls)
                cls._instance.db_path = db_path
                cls._instance.conn = None
                cls._instance._initialize_db()
            return cls._instance

    def _get_connection(self):
        """Потокобезопасное получение соединения с базой данных"""
        with self._connection_lock:
            if self.conn is None:
                self.conn = sqlite3.connect(
                    self.db_path,
                    check_same_thread=False  # Разрешаем использование в разных потоках
                )
                self.conn.row_factory = sqlite3.Row
            return self.conn

    def _execute_with_lock(self, query, params=None, commit=False):
        """Универсальный метод для выполнения запросов с блокировкой"""
        with self._connection_lock:
            conn = self._get_connection()
            cursor = conn.cursor()
            try:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)

                if commit:
                    conn.commit()

                if query.strip().upper().startswith('SELECT'):
                    return cursor.fetchall()
                return True
            except Exception as e:
                if commit:
                    conn.rollback()
                print(f"Ошибка выполнения запроса: {e}")
                raise
            finally:
                cursor.close()

    def _initialize_db(self):
        """Инициализация таблиц в базе данных с блокировкой"""
        try:
            # Таблица пользователей
            self._execute_with_lock('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                email TEXT UNIQUE,
                grade INTEGER,
                user_type TEXT DEFAULT 'student',
                registration_date TEXT NOT NULL
            )
            ''', commit=True)

            # Таблица предметов
            self._execute_with_lock('''
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT
            )
            ''', commit=True)

            # Таблица прогресса
            self._execute_with_lock('''
            CREATE TABLE IF NOT EXISTS user_progress (
                user_id INTEGER NOT NULL,
                subject_id INTEGER NOT NULL,
                topic TEXT NOT NULL,
                score REAL DEFAULT 0,
                last_updated TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id),
                FOREIGN KEY (subject_id) REFERENCES subjects (id),
                PRIMARY KEY (user_id, subject_id, topic)
            )
            ''', commit=True)

            # Таблица тестов
            self._execute_with_lock('''
            CREATE TABLE IF NOT EXISTS assessments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                subject_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                score REAL NOT NULL,
                details TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users (id),
                FOREIGN KEY (subject_id) REFERENCES subjects (id)
            )
            ''', commit=True)

            # Добавляем базовые предметы
            self._seed_subjects()
        except Exception as e:
            print(f"Ошибка инициализации БД: {e}")
            raise

    def _seed_subjects(self):
        """Добавление основных школьных предметов"""
        subjects = [
            ('Математика', 'Алгебра и геометрия'),
            ('Русский язык', 'Грамматика и орфография'),
            ('Физика', 'Основы физики'),
            ('Информатика', 'Программирование и алгоритмы'),
            ('История', 'История России и мира')
        ]

        # Проверяем, есть ли уже предметы
        count = self._execute_with_lock("SELECT COUNT(*) FROM subjects")[0][0]

        if count == 0:
            try:
                with self._connection_lock:
                    conn = self._get_connection()
                    cursor = conn.cursor()
                    cursor.executemany(
                        "INSERT INTO subjects (name, description) VALUES (?, ?)",
                        subjects
                    )
                    conn.commit()
            except Exception as e:
                conn.rollback()
                print(f"Ошибка добавления предметов: {e}")
                raise

    def create_user(self, user_data):
        """Создание нового пользователя с блокировкой"""
        try:
            result = self._execute_with_lock(
                '''
                INSERT INTO users 
                (username, password_hash, email, grade, user_type, registration_date)
                VALUES (?, ?, ?, ?, ?, ?)
                ''',
                (
                    user_data['username'],
                    generate_password_hash(user_data['password']),
                    user_data.get('email'),
                    user_data.get('grade'),
                    user_data.get('user_type', 'student'),
                    datetime.now().isoformat()
                ),
                commit=True
            )
            return result
        except sqlite3.IntegrityError as e:
            print(f"Ошибка создания пользователя: {e}")
            return False

    def authenticate_user(self, username, password):
        """Аутентификация пользователя с блокировкой"""
        try:
            result = self._execute_with_lock(
                '''
                SELECT id, username, password_hash 
                FROM users 
                WHERE username = ?
                ''',
                (username,)
            )

            if result and check_password_hash(result[0]['password_hash'], password):
                return {
                    'id': result[0]['id'],
                    'username': result[0]['username']
                }
            return None
        except Exception as e:
            print(f"Ошибка аутентификации: {e}")
            return None

    def get_user_progress(self, user_id):
        """Получение прогресса пользователя с блокировкой"""
        try:
            results = self._execute_with_lock(
                '''
                SELECT s.name AS subject, up.topic, up.score
                FROM user_progress up
                JOIN subjects s ON up.subject_id = s.id
                WHERE up.user_id = ?
                ''',
                (user_id,)
            )

            progress = {}
            for row in results:
                subject = row['subject']
                if subject not in progress:
                    progress[subject] = []
                progress[subject].append({
                    'topic': row['topic'],
                    'score': row['score']
                })

            return progress
        except Exception as e:
            print(f"Ошибка получения прогресса: {e}")
            return {}

    def save_assessment_results(self, user_id, subject, results):
        """Сохранение результатов тестирования с блокировкой"""
        try:
            with self._connection_lock:
                conn = self._get_connection()
                cursor = conn.cursor()

                # Получаем ID предмета
                cursor.execute('SELECT id FROM subjects WHERE name = ?', (subject,))
                subject_row = cursor.fetchone()
                if not subject_row:
                    raise ValueError(f"Предмет {subject} не найден")

                subject_id = subject_row['id']

                # Сохраняем результаты теста
                cursor.execute(
                    '''
                    INSERT INTO assessments 
                    (user_id, subject_id, date, score, details)
                    VALUES (?, ?, ?, ?, ?)
                    ''',
                    (
                        user_id,
                        subject_id,
                        datetime.now().isoformat(),
                        results['score'],
                        json.dumps(results)
                    )
                )

                # Сохраняем прогресс по темам
                for topic, score in results['topic_scores'].items():
                    cursor.execute(
                        '''
                        INSERT OR REPLACE INTO user_progress 
                        (user_id, subject_id, topic, score, last_updated)
                        VALUES (?, ?, ?, ?, ?)
                        ''',
                        (
                            user_id,
                            subject_id,
                            topic,
                            score,
                            datetime.now().isoformat()
                        )
                    )

                conn.commit()
                return True
        except Exception as e:
            if 'conn' in locals():
                conn.rollback()
            print(f"Ошибка сохранения результатов: {e}")
            return False

    def get_subjects(self):
        """Получение списка всех предметов с блокировкой"""
        try:
            results = self._execute_with_lock(
                'SELECT id, name, description FROM subjects'
            )
            return [dict(row) for row in results]
        except Exception as e:
            print(f"Ошибка получения предметов: {e}")
            return []

    def close(self):
        """Безопасное закрытие соединения с блокировкой"""
        with self._connection_lock:
            if self.conn is not None:
                self.conn.close()
                self.conn = None

    def get_user_by_id(self, user_id):
        """Получение пользователя по ID с блокировкой"""
        try:
            result = self._execute_with_lock(
                'SELECT * FROM users WHERE id = ?',
                (user_id,)
            )
            return dict(result[0]) if result else None
        except Exception as e:
            print(f"Ошибка получения пользователя: {e}")
            return None

    def update_user(self, user_id, update_data):
        """Обновление данных пользователя с блокировкой"""
        try:
            set_clause = ", ".join(f"{k} = ?" for k in update_data)
            values = list(update_data.values())
            values.append(user_id)

            return self._execute_with_lock(
                f'''
                UPDATE users 
                SET {set_clause}
                WHERE id = ?
                ''',
                values,
                commit=True
            )
        except Exception as e:
            print(f"Ошибка обновления пользователя: {e}")
            return False

    def username_exists(self, username):
        """Проверка существования пользователя с блокировкой"""
        try:
            result = self._execute_with_lock(
                'SELECT 1 FROM users WHERE username = ?',
                (username,)
            )
            return bool(result)
        except Exception as e:
            print(f"Ошибка проверки имени пользователя: {e}")
            return False

    def email_exists(self, email):
        """Проверка существования email с блокировкой"""
        try:
            result = self._execute_with_lock(
                'SELECT 1 FROM users WHERE email = ?',
                (email,)
            )
            return bool(result)
        except Exception as e:
            print(f"Ошибка проверки email: {e}")
            return False

    def get_recent_assessments(self, user_id, limit=5):
        """Получение последних тестов пользователя"""
        try:
            results = self._execute_with_lock(
                '''
                SELECT a.date, s.name as subject, a.score
                FROM assessments a
                JOIN subjects s ON a.subject_id = s.id
                WHERE a.user_id = ?
                ORDER BY a.date DESC
                LIMIT ?
                ''',
                (user_id, limit)
            )
            return [dict(row) for row in results]
        except Exception as e:
            print(f"Ошибка получения тестов: {e}")
            return []

    def get_detailed_progress(self, user_id):
        """Получение детального прогресса"""
        try:
            results = self._execute_with_lock(
                '''
                SELECT s.name as subject, 
                       up.topic, 
                       up.score,
                       up.last_updated
                FROM user_progress up
                JOIN subjects s ON up.subject_id = s.id
                WHERE up.user_id = ?
                ORDER BY s.name, up.topic
                ''',
                (user_id,)
            )

            progress = {}
            for row in results:
                subject = row['subject']
                if subject not in progress:
                    progress[subject] = []
                progress[subject].append(dict(row))

            return progress
        except Exception as e:
            print(f"Ошибка получения прогресса: {e}")
            return {}

    def __del__(self):
        """Деструктор для автоматического закрытия соединения"""
        self.close()


if __name__ == '__main__':
    # Тестирование работы базы данных
    db = Database()
    try:
        print("Доступные предметы:", db.get_subjects())

        # Тест создания пользователя
        user_data = {
            'username': 'test_user',
            'password': 'test123',
            'grade': 10,
            'email': 'test@example.com'
        }
        if db.create_user(user_data):
            print("Пользователь создан успешно")

            # Тест аутентификации
            auth_result = db.authenticate_user('test_user', 'test123')
            print("Аутентификация:", auth_result)

            # Тест обновления пользователя
            if auth_result:
                update_result = db.update_user(
                    auth_result['id'],
                    {'grade': 11, 'email': 'new@example.com'}
                )
                print("Обновление пользователя:", update_result)

                # Тест получения пользователя
                user = db.get_user_by_id(auth_result['id'])
                print("Данные пользователя:", user)
        else:
            print("Ошибка создания пользователя")

    finally:
        db.close()