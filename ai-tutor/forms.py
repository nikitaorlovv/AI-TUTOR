from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SelectField, validators

class RegistrationForm(FlaskForm):
    username = StringField('Имя пользователя', [
        validators.DataRequired(),
        validators.Length(min=4, max=25)
    ])
    password = PasswordField('Пароль', [
        validators.DataRequired(),
        validators.Length(min=6)
    ])
    email = StringField('Email', [
        validators.Email(),
        validators.Optional()
    ])
    grade = SelectField('Класс', choices=[
        ('9', '9 класс'),
        ('10', '10 класс'),
        ('11', '11 класс')
    ], validators=[validators.DataRequired()])

class LoginForm(FlaskForm):
    username = StringField('Имя пользователя', [
        validators.DataRequired()
    ])
    password = PasswordField('Пароль', [
        validators.DataRequired()
    ])