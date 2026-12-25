"""Ссылки YaCUT и реестр отправленных заданий."""

from . import db


class Job(db.Model):
    """Отличать неизвестный task_id от известной ожидающей задачи."""

    id = db.Column(db.String(36), primary_key=True)
    submission = db.Column(db.String(16), nullable=False, default='sending')
    created = db.Column(db.DateTime, server_default=db.func.now())


class URLMap(db.Model):
    """Хранить короткую ссылку независимо от временных файлов задания."""

    __tablename__ = 'URL_map'

    id = db.Column(db.Integer, primary_key=True)
    original = db.Column(db.String(1024), nullable=False)
    short = db.Column(db.String(16), unique=True, nullable=False)
    timestamp = db.Column(db.DateTime, server_default=db.func.now())
    job_id = db.Column(db.String(36), db.ForeignKey('job.id'))
    file_index = db.Column(db.Integer)
    __table_args__ = (db.UniqueConstraint('job_id', 'file_index', name='uq_job_file'),)
