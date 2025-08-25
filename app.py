from flask import Flask, render_template, redirect, url_for, flash, request, abort
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from config import config
from models import db, User, Project, Bug, Comment
from forms import RegistrationForm, LoginForm, BugForm, ProjectForm, CommentForm

# Initialize Flask app
app = Flask(__name__)
app.config.from_object(config['default'])

# Initialize database
db.init_app(app)

# Initialize Login Manager
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# ----------------- ROUTES -----------------

@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('home.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    form = RegistrationForm()
    if form.validate_on_submit():
        user = User(username=form.username.data, email=form.email.data)
        user.set_password(form.password.data)
        db.session.add(user)
        db.session.commit()
        flash('Registration successful! Please log in.', 'success')
        return redirect(url_for('login'))

    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))

    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))
        else:
            flash('Login failed. Check username and password.', 'danger')

    return render_template('login.html', form=form)

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('home'))

@app.route('/dashboard')
@login_required
def dashboard():
    user_projects = Project.query.filter_by(created_by=current_user.id).all()
    assigned_bugs = Bug.query.filter_by(assigned_to=current_user.id).all()
    created_bugs = Bug.query.filter_by(created_by=current_user.id).all()
    return render_template('dashboard.html',
                           user_projects=user_projects,
                           assigned_bugs=assigned_bugs,
                           created_bugs=created_bugs)

@app.route('/projects')
@login_required
def projects():
    projects = Project.query.all()
    return render_template('projects.html', projects=projects)

@app.route('/project/new', methods=['GET', 'POST'])
@login_required
def new_project():
    form = ProjectForm()
    if form.validate_on_submit():
        project = Project(
            name=form.name.data,
            description=form.description.data,
            created_by=current_user.id
        )
        db.session.add(project)
        db.session.commit()
        flash('Project created successfully!', 'success')
        return redirect(url_for('projects'))
    return render_template('new_project.html', form=form)

@app.route('/bugs')
@login_required
def bugs():
    # Get filter parameters from query string
    search = request.args.get('search', '')
    status = request.args.get('status', '')
    priority = request.args.get('priority', '')
    severity = request.args.get('severity', '')
    project_id = request.args.get('project_id', '')
    assigned_to = request.args.get('assigned_to', '')
    
    # Start with base query
    query = Bug.query
    
    # Apply filters if provided
    if search:
        query = query.filter(Bug.title.ilike(f'%{search}%') | Bug.description.ilike(f'%{search}%'))
    if status:
        query = query.filter(Bug.status == status)
    if priority:
        query = query.filter(Bug.priority == priority)
    if severity:
        query = query.filter(Bug.severity == severity)
    if project_id:
        query = query.filter(Bug.project_id == project_id)
    if assigned_to:
        query = query.filter(Bug.assigned_to == assigned_to)
    
    # Get filtered bugs
    bugs = query.all()
    
    # Get all projects and users for filter dropdowns
    projects = Project.query.all()
    users = User.query.all()
    
    return render_template('bugs.html', 
                         bugs=bugs, 
                         projects=projects, 
                         users=users,
                         current_filters={
                             'search': search,
                             'status': status,
                             'priority': priority,
                             'severity': severity,
                             'project_id': project_id,
                             'assigned_to': assigned_to
                         })

@app.route('/bug/new', methods=['GET', 'POST'])
@login_required
def new_bug():
    form = BugForm()
    projects = Project.query.all()
    users = User.query.all()
    if form.validate_on_submit():
        bug = Bug(
            title=form.title.data,
            description=form.description.data,
            status=form.status.data,
            priority=form.priority.data,
            severity=form.severity.data,
            project_id=request.form.get('project_id'),
            assigned_to=request.form.get('assigned_to'),
            created_by=current_user.id
        )
        db.session.add(bug)
        db.session.commit()
        flash('Bug reported successfully!', 'success')
        return redirect(url_for('bugs'))
    return render_template('new_bug.html', form=form, projects=projects, users=users)

@app.route('/bug/<int:bug_id>')
@login_required
def bug_detail(bug_id):
    bug = Bug.query.get_or_404(bug_id)
    form = CommentForm()
    return render_template('bug_detail.html', bug=bug, form=form)

@app.route('/bug/<int:bug_id>/comment', methods=['POST'])
@login_required
def add_comment(bug_id):
    bug = Bug.query.get_or_404(bug_id)
    form = CommentForm()
    if form.validate_on_submit():
        comment = Comment(
            bug_id=bug_id,
            user_id=current_user.id,
            comment=form.comment.data
        )
        db.session.add(comment)
        db.session.commit()
        flash('Comment added successfully!', 'success')
    return redirect(url_for('bug_detail', bug_id=bug_id))

@app.route('/bug/<int:bug_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_bug(bug_id):
    bug = Bug.query.get_or_404(bug_id)
    if bug.created_by != current_user.id:
        abort(403)
    form = BugForm(obj=bug)
    projects = Project.query.all()
    users = User.query.all()
    if form.validate_on_submit():
        bug.title = form.title.data
        bug.description = form.description.data
        bug.status = form.status.data
        bug.priority = form.priority.data
        bug.severity = form.severity.data
        bug.project_id = request.form.get('project_id')
        bug.assigned_to = request.form.get('assigned_to')
        db.session.commit()
        flash('Bug updated successfully!', 'success')
        return redirect(url_for('bug_detail', bug_id=bug_id))
    return render_template('edit_bug.html', form=form, bug=bug, projects=projects, users=users)

@app.route('/bug/<int:bug_id>/delete', methods=['POST'])
@login_required
def delete_bug(bug_id):
    bug = Bug.query.get_or_404(bug_id)
    if bug.created_by != current_user.id:
        abort(403)
    db.session.delete(bug)
    db.session.commit()
    flash('Bug deleted successfully!', 'success')
    return redirect(url_for('bugs'))

@app.route('/project/<int:project_id>/delete', methods=['POST'])
@login_required
def delete_project(project_id):
    project = Project.query.get_or_404(project_id)
    if project.created_by != current_user.id:
        flash('You are not authorized to delete this project.', 'danger')
        return redirect(url_for('projects'))
    
    # Delete all bugs and comments associated with this project
    bugs = Bug.query.filter_by(project_id=project_id).all()
    for bug in bugs:
        # Delete all comments for each bug
        Comment.query.filter_by(bug_id=bug.id).delete()
        db.session.delete(bug)
    
    # Delete the project
    db.session.delete(project)
    db.session.commit()
    flash('Project deleted successfully!', 'success')
    return redirect(url_for('projects'))

# ----------------- MAIN -----------------
if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True)
