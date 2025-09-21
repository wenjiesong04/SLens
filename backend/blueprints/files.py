from datetime import datetime
from datetime import timedelta
from datetime import date
from flask import Blueprint, render_template, session, redirect, url_for, flash, jsonify, make_response, current_app
from blueprints.forms import TodoForm
from exts import db
from flask import request
from models import UserModel, TodoModel, UserTodoModel
from utils.notification import add_notification