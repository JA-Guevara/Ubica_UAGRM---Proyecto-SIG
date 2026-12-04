"""Desarrollo: tu computadora. Es el entorno por defecto de manage.py."""
from .base import *  # noqa: F401,F403
from .base import env

DEBUG = env.bool('DEBUG', default=True)
