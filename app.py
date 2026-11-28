from flask import Flask
from flask_login import LoginManager

from config import Config
from database import get_db

from routes.main import main_bp
from routes.auth import auth_bp
from routes.admin import admin_bp
from routes.examiner import examiner_bp
from routes.user import student_bp

from models.user import User


login_manager = LoginManager()
login_manager.login_view = "auth.login"


@login_manager.user_loader
def load_user(user_id):
    db = get_db()

    user_row = db.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    ).fetchone()

    if user_row is None:
        return None

    return User(user_row)


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)

    login_manager.init_app(app)

    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(examiner_bp)
    app.register_blueprint(student_bp)

    @app.teardown_appcontext
    def close_db(exception=None):
        db = get_db()

        if db is not None:
            db.close()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)