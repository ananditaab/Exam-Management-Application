from flask_login import UserMixin


class User(UserMixin):
    def __init__(self, user_row):
        self._row = user_row
        self.id = user_row["id"]
        self.name = user_row["name"]
        self.email = user_row["email"]
        self.password_hash = user_row["password_hash"]
        self.role = user_row["role"]
        self.status = user_row["status"]
        self.department = user_row["department"]
        self.contact_number = user_row["contact_number"]

    def get_id(self):
        return str(self.id)

    def __getitem__(self, key):
        return self._row[key]

    @property
    def is_active(self):
        return self.status != "disabled"

    @property
    def is_authenticated(self):
        return True

    @property
    def is_anonymous(self):
        return False

    def is_admin(self):
        return self.role == "admin"

    def is_examiner(self):
        return self.role == "examiner"

    def is_student(self):
        return self.role == "student"