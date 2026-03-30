import os
import sys


def main() -> None:
    if "DJANGO_SETTINGS_MODULE" not in os.environ:
        print(
            "Error: DJANGO_SETTINGS_MODULE environment variable is not set.\n"
            "Set it to your Django settings module, e.g.:\n"
            "  DJANGO_SETTINGS_MODULE=myproject.settings python -m django_silk_mcp",
            file=sys.stderr,
        )
        sys.exit(1)

    os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

    import django

    django.setup()

    from django_silk_mcp.server import create_server

    server = create_server()
    server.run()


if __name__ == "__main__":
    main()
