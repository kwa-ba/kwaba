"""Demo events of the ticketing (ADR-070), to try the public pages. Created as the team would, always in the future."""
from datetime import datetime, time, timedelta, timezone

from django.core.management.base import BaseCommand

from apps.billetterie.domain.entities import PUBLIC, Category, Moment
from apps.billetterie.infrastructure.container import event_service
from apps.billetterie.infrastructure.persistence.models import EventModel
from config.demo import refuser_en_production

PARTY = [
    Category('Standard', 5000, 200, perks=['Accès à la soirée', 'Bars et cuisine locale', 'Accueil et assistance']),
    Category('Premium', 10000, 50, perks=['Près de la scène', 'Bar réservé', 'Entrée rapide', 'Place assise']),
    Category('VIP', 15000, 30, perks=['Face à la scène', 'Tente VIP', 'Repas et boissons', 'Entrée prioritaire']),
    Category('Salon Élite', 150000, 2, places=8, max_per_order=1,
             perks=['Vue sur la mer', 'Boissons à volonté', 'Hôte dédié']),
]
# Title, description, then its moments: name, days from today, first hour (Lomé is on UTC), length, place, categories
EVENTS = [
    ('Soirée en bord de mer', 'Musique live, cuisine locale et coucher de soleil. Ouverture des portes à 18 h 30.',
     [('Soirée', 30, 20, 6, "Plage d'Avépozo, Lomé", PARTY)]),
    ('Festival des saveurs', 'Deux jours pour goûter les cuisines du Togo.',
     [('Premier jour', 45, 11, 9, 'Lomé', [Category('Entrée', 2500, 300)]),
      ('Deuxième jour', 46, 11, 9, 'Lomé', [Category('Entrée', 2500, 280), Category('Dégustation', 7500, 100)])]),
    ("Regards d'ici", 'Exposition de jeunes photographes.',
     [('Exposition', 60, 10, 8, 'Lomé', [Category('Entrée libre', 0, 100)])]),
]


class Command(BaseCommand):
    help = "Crée des événements publics d'exemple (idempotent, hors production)."

    def handle(self, *args, **options):
        refuser_en_production()
        service, created = event_service(), 0
        today = datetime.now(timezone.utc).date()
        for title, description, moments in EVENTS:
            if EventModel.objects.filter(title=title, created_by_id=None).exists():
                continue
            found = []
            for name, days, hour, length, place, categories in moments:
                starts_at = datetime.combine(today + timedelta(days=days), time(hour), timezone.utc)
                found.append(Moment(name, starts_at, starts_at + timedelta(hours=length), place, 400, 20,
                                    categories=categories))
            event = service.create({'kind': PUBLIC, 'title': title, 'description': description, 'moments': found}, None)
            service.publish(event.id)
            created += 1
        self.stdout.write(self.style.SUCCESS(f"{created} événement(s) d'exemple créé(s)."))
