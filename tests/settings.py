"""
Minimal Django settings for running the test suite.
"""

SECRET_KEY = 'test'

INSTALLED_APPS = [
    'django.contrib.contenttypes',
    'django.contrib.auth',
    'rest_framework',
    'drf_rehive_extras',
]

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

USE_TZ = True

# Not UTC, so the tests catch a conversion that reads the local time zone.
TIME_ZONE = 'America/New_York'
