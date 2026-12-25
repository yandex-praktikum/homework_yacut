"""Формы сохраняют привычные имена полей и защищены CSRF-токеном."""

from flask_wtf import FlaskForm
from flask_wtf.file import FileRequired, MultipleFileField
from wtforms import StringField, SubmitField, URLField
from wtforms.validators import DataRequired, Length, Optional, Regexp


class LinkForm(FlaskForm):
    """Создание короткой ссылки через главную страницу."""

    original_link = URLField('Длинная ссылка', validators=[DataRequired(), Length(max=1024)])
    custom_id = StringField(
        'Ваш вариант короткой ссылки',
        validators=[Optional(), Length(max=16), Regexp(r'^[a-zA-Z0-9]+$')],
    )
    submit = SubmitField('Создать')


class UploadForm(FlaskForm):
    """Выбор одной пачки файлов."""

    files = MultipleFileField('Файлы', validators=[FileRequired(message='Выберите хотя бы один файл.')])
    submit = SubmitField('Загрузить и опубликовать')
