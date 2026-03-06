from random import randint, uniform

from faker.providers import BaseProvider


class AWBProvider(BaseProvider):
    """Generate fake Annual Water Balance Data."""

    def generate_awb(self) -> dict:
        """Generate a fake Annual Water Balance Data."""
        return {
            "weighted_a": uniform(a=0.02, b=0.15),
            "uid": f"{randint(0, 99)}_{randint(10000, 999999)}",
            "id": randint(0, 100000),
        }
