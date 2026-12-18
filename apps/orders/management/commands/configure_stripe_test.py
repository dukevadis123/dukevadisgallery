from getpass import getpass
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Save Stripe test keys to the local ignored .env file."

    def handle(self, *args, **options):
        publishable_key = input("Stripe test publishable key (pk_test_...): ").strip()
        secret_key = getpass("Stripe test secret key (sk_test_...): ").strip()
        webhook_secret = getpass(
            "Stripe test webhook signing secret (whsec_..., optional): "
        ).strip()

        if not publishable_key.startswith("pk_test_"):
            raise CommandError("Publishable key must start with pk_test_.")
        if not secret_key.startswith("sk_test_"):
            raise CommandError("Secret key must start with sk_test_.")
        if webhook_secret and not webhook_secret.startswith("whsec_"):
            raise CommandError("Webhook signing secret must start with whsec_.")

        env_path = Path(__file__).resolve().parents[4] / ".env"
        values = {
            "STRIPE_MODE": "test",
            "STRIPE_PUBLISHABLE_KEY": publishable_key,
            "STRIPE_SECRET_KEY": secret_key,
            "STRIPE_WEBHOOK_SECRET": webhook_secret,
        }

        existing = {}
        if env_path.exists():
            for line in env_path.read_text(encoding="utf-8").splitlines():
                if "=" in line and not line.lstrip().startswith("#"):
                    key, value = line.split("=", 1)
                    existing[key.strip()] = value

        existing.update(values)
        lines = [f"{key}={value}" for key, value in existing.items()]
        env_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

        self.stdout.write(
            self.style.SUCCESS(
                f"Saved Stripe test configuration to {env_path.name}. "
                "It is ignored by Git."
            )
        )
