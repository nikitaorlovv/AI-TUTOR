import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import generate_password_hash
from utils.database import Database
from utils.content_gen import ContentGenerator
from utils.test_system import TestSystem
from forms import RegistrationForm, LoginForm
import logging

# Настройка логов
logging.basicConfig(level=logging.DEBUG)
logger = logging.getLogger(__name__)

app = Flask(__name__)
secret_key = os.environ.get('AI_TUTOR_SECRET_KEY')
if not secret_key:
    raise RuntimeError('Set AI_TUTOR_SECRET_KEY before starting the application.')
app.config['SECRET_KEY'] = secret_key
app.config['PERMANENT_SESSION_LIFETIME'] = 3600

# Инициализация
csrf = CSRFProtect(app)
db = Database()
content_gen = ContentGenerator()
test_system = TestSystem()

@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """Регистрация нового пользователя"""
    form = RegistrationForm()

    if form.validate_on_submit():
        user_data = {
            'username': form.username.data,
            'password': form.password.data,
            'grade': int(form.grade.data),
            'email': form.email.data
        }

        if db.create_user(user_data):
            flash('Регистрация успешна! Теперь войдите.', 'success')
            return redirect(url_for('login'))
        else:
            flash('Этот логин уже занят', 'error')

    return render_template('register.html', form=form)


@app.route('/login', methods=['GET', 'POST'])
def login():
    """Аутентификация пользователя"""
    form = LoginForm()

    if form.validate_on_submit():
        user = db.authenticate_user(form.username.data, form.password.data)
        if user:
            session.permanent = True
            session['user_id'] = user['id']
            session['username'] = user['username']

            # Получаем дополнительные данные пользователя
            user_info = db.get_user_by_id(user['id'])
            if user_info:
                session['grade'] = user_info.get('grade', 9)
                session['user_type'] = user_info.get('user_type', 'student')

            flash('Вы успешно вошли в систему!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Неверные учетные данные', 'error')

    return render_template('login.html', form=form)


@app.route('/dashboard')
def dashboard():
    """Личный кабинет пользователя"""
    if 'user_id' not in session:
        flash('Пожалуйста, войдите в систему', 'warning')
        return redirect(url_for('login'))

    user_id = session['user_id']
    progress = db.get_user_progress(user_id)
    assessments = db.get_recent_assessments(user_id, limit=5)

    return render_template('dashboard.html',
                           username=session['username'],
                           grade=session.get('grade', 9),
                           progress=progress,
                           assessments=assessments)


@app.route('/test/<subject>', methods=['GET', 'POST'])
def test(subject):
    """Страница тестирования"""
    if 'user_id' not in session:
        return redirect(url_for('login'))

    if request.method == 'POST':
        results = {
            'score': test_system.calculate_score(request.form),
            'topic_scores': test_system.get_topic_scores(request.form)
        }

        if db.save_assessment_results(session['user_id'], subject, results):
            flash('Результаты теста сохранены!', 'success')
        else:
            flash('Ошибка сохранения результатов', 'error')

        return redirect(url_for('dashboard'))

    questions = test_system.generate_test_questions(subject, session.get('grade', 9))
    return render_template('test.html',
                           subject=subject,
                           questions=questions)


@app.route('/lesson/<topic>')
def lesson(topic):
    """Генерация урока по теме"""
    if 'user_id' not in session:
        return redirect(url_for('login'))

    lesson_data = content_gen.generate_lesson(
        user_id=session['user_id'],
        topic=topic,
        grade=session.get('grade', 9)
    )

    return render_template('lesson.html',
                           lesson=lesson_data,
                           topic=topic)


@app.route('/progress')
def progress():
    """Страница с подробным прогрессом"""
    if 'user_id' not in session:
        return redirect(url_for('login'))

    progress_data = db.get_detailed_progress(session['user_id'])
    return render_template('progress.html',
                           progress=progress_data,
                           username=session['username'])


@app.route('/logout')
def logout():
    """Выход из системы"""
    session.clear()
    flash('Вы успешно вышли из системы', 'info')
    return redirect(url_for('index'))


@app.teardown_appcontext
def close_db_connection(exception):
    """Закрытие соединения с БД при завершении контекста"""
    db.close()


def create_app():
    db = Database()
    content_gen = ContentGenerator()
    test_system = TestSystem()

    return app, db, content_gen, test_system


app, db, content_gen, test_system = create_app()


if __name__ == '__main__':
    app.run(debug=True)