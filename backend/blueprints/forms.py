
from wtforms import StringField, PasswordField, EmailField, Form
from wtforms.validators import DataRequired, Email, Length


class RegisterForm(Form):
    email = EmailField(validators=[Email(message="Email format error!"), DataRequired(message="Email can not be empty!")])
    username = StringField(validators=[DataRequired(message="Username can not be empty!"), Length(min=1, max=20, message="Username length is between 1-20 bits!")])
    password = PasswordField(validators=[DataRequired(message="Password can not be empty!"), Length(min=6, max=20, message="Password length is between 6-20 bits!")])
    captcha = StringField(validators=[DataRequired(message="Captcha can not be empty!"), Length(min=6, max=6, message="Captcha must be 6 characters!")])


class LoginForm(Form):
    email = EmailField(validators=[Email(message="Email format error!"), DataRequired(message="Email can not be empty!")])
    password = PasswordField(validators=[DataRequired(message="Password can not be empty!"), Length(min=6, max=20, message="Password length is between 6-20 bits!")])
