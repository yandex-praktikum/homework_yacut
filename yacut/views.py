"""HTML-интерфейс сокращателя и фоновой загрузки."""

from flask import abort, flash, jsonify, redirect, render_template, request, url_for

from . import app, db
from .forms import LinkForm, UploadForm
from .links import create_link, find_link
from .uploads import job_state, submit


@app.route('/', methods=['GET', 'POST'])
def index():
    form = LinkForm()
    short_url = None
    if form.validate_on_submit():
        try:
            link = create_link(form.original_link.data, form.custom_id.data)
        except ValueError as error:
            flash(str(error))
        else:
            db.session.commit()
            short_url = url_for('follow', short_id=link.short, _external=True)
    return render_template('index.html', form=form, short_url=short_url)


@app.get('/<short_id>')
def follow(short_id):
    link = find_link(short_id)
    if link is None:
        abort(404)
    return redirect(link.original)


@app.route('/files', methods=['GET', 'POST'])
def files_page():
    form = UploadForm()
    status_code = 200
    if form.validate_on_submit():
        response, status_code = submit()
        if status_code == 202:
            return redirect(response.json['page_url'], code=303)
        flash(response.json['error']['message'])
        if response.json.get('task_id'):
            task_id = response.json['task_id']
            return redirect(url_for('page', task_id=task_id), code=303)
    elif request.method == 'POST':
        status_code = 400
    return render_template('files.html', form=form), status_code


@app.get('/tasks/<task_id>/')
def page(task_id):
    data = job_state(task_id)
    if data is None:
        abort(404)
    return render_template('task.html', data=data)


@app.get('/health')
def health():
    return jsonify(status='ok')
