import os


BASE_DIR = os.path.abspath(
    os.path.dirname(__file__)
)


class Config:
    SECRET_KEY = os.environ.get(
        "SECRET_KEY",
        "exam-portal-secret-key"
    )

    DATABASE = os.path.join(
        BASE_DIR,
        "instance",
        "examination.db"
    )

    ADMIN_EMAIL = "admin@gmail.com"
    ADMIN_PASSWORD = "12345"