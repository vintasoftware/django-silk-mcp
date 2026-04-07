import os

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ.get("POSTGRES_DB", "silk_mcp_test"),
        "USER": os.environ.get("POSTGRES_USER", "silk_mcp"),
        "PASSWORD": os.environ.get("POSTGRES_PASSWORD", "silk_mcp"),
        "HOST": os.environ.get("POSTGRES_HOST", "localhost"),
        "PORT": os.environ.get("POSTGRES_PORT", "5433"),
        "TEST": {
            "NAME": "silk_mcp_test",
        },
    },
}

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "silk",
    "django_silk_mcp",
]

USE_TZ = True

SILKY_PYTHON_PROFILER = False
DJANGO_MCP_GET_SERVER_INSTRUCTIONS_TOOL = False

ROOT_URLCONF = "tests.urls"
