"""Ten demo events of the ticketing (ADR-070), to try the pages, the orders and the entrance. Created as the team would,
always in the future; everything about them is invented."""
from datetime import datetime, timedelta, timezone

from django.core.management.base import BaseCommand

from apps.billetterie.domain.entities import PUBLIC, Category, Moment
from apps.billetterie.infrastructure.container import event_service
from apps.billetterie.infrastructure.persistence.models import EventModel
from config.demo import refuser_en_production

from ._demo_posters import draw_poster

NIGHT, SUN, SEA, LEAF = (('#1a1033', '#c2410c', '#7c3aed'), ('#5b1f0a', '#f59e0b', '#ef6a3a'),
                         ('#06302f', '#2fa391', '#f2a93b'), ('#12301c', '#65a30d', '#f59e0b'))


def party() -> list[Category]:
    return [
        Category('Standard', 5000, 200, perks=['Accès à la soirée', 'Bars et cuisine locale', 'Accueil et assistance']),
        Category('Premium', 10000, 50, perks=['Près de la scène', 'Bar réservé', 'Entrée rapide', 'Place assise']),
        Category('VIP', 15000, 30, perks=['Face à la scène', 'Tente VIP', 'Repas et boissons', 'Entrée prioritaire']),
        Category('Salon Élite', 150000, 2, places=8, max_per_order=1,
                 perks=['Vue sur la mer', 'Boissons à volonté', 'Hôte dédié']),
    ]


# Title, description, colours of the poster, then the moments: name, days from today, hour (None: in six hours), length,
# place, categories. Capacity 400, reserve 20.
EVENTS = [
    # The entrance opens the day before: this one can be scanned at once, with free tickets
    ('Portes ouvertes', "Visite guidée et rafraîchissements. Billets gratuits : idéal pour essayer le scan à l'entrée.", LEAF,
     [('Visite', 0, None, 6, 'Lomé', [Category('Entrée libre', 0, 200), Category('Groupe', 0, 20, places=6)])]),
    ('Soirée en bord de mer', 'Musique live, cuisine locale et coucher de soleil. Ouverture des portes à 18 h 30.', SEA,
     [('Soirée', 12, 20, 6, "Plage d'Avépozo, Lomé", party())]),
    ('Nuit du rire', 'Quatre humoristes, une scène, deux heures sans pause.', NIGHT,
     [('Spectacle', 16, 19, 3, 'Lomé', [Category('Balcon', 3000, 120), Category('Orchestre', 7000, 150)])]),
    ('Conférence Jeunes et métiers', "Rencontres avec des professionnels, ateliers de CV et stands d'écoles.", SEA,
     [('Conférence', 20, 9, 8, 'Lomé', [Category('Étudiant', 0, 250), Category('Professionnel', 10000, 100)])]),
    ('Concert au bord du lac', 'Rythmes traditionnels et modernes, les pieds dans le sable.', SUN,
     [('Concert', 25, 18, 5, 'Togoville', party())]),
    ('Tournoi de foot de quartier', 'Huit équipes, une coupe, et de quoi manger sur place.', LEAF,
     [('Qualifications', 30, 8, 9, 'Lomé', [Category('Tribune', 1000, 300)]),
      ('Finale', 31, 15, 4, 'Lomé', [Category('Tribune', 2000, 280), Category('Loge', 40000, 5, places=10)])]),
    ('Festival des saveurs', 'Deux jours pour goûter les cuisines du Togo.', SUN,
     [('Premier jour', 45, 11, 9, 'Lomé', [Category('Entrée', 2500, 300)]),
      ('Deuxième jour', 46, 11, 9, 'Lomé', [Category('Entrée', 2500, 280), Category('Dégustation', 7500, 100)])]),
    ("Regards d'ici", 'Exposition de jeunes photographes.', NIGHT,
     [('Exposition', 60, 10, 8, 'Lomé', [Category('Entrée libre', 0, 100)])]),
    ('Défilé Pagne et création', 'Dix créateurs présentent leur collection autour du pagne.', SUN,
     [('Défilé', 75, 19, 4, 'Lomé', [Category('Standard', 8000, 200), Category('Premier rang', 25000, 40,
                                                                              perks=['Premier rang', 'Cocktail'])])]),
    ('Gala de fin de saison', 'Dîner assis, orchestre et piste de danse.', NIGHT,
     [('Gala', 90, 19, 6, 'Kpalimé', [Category('Place', 20000, 100, perks=['Dîner compris']),
                                      Category('Table de 8', 150000, 15, places=8, max_per_order=2,
                                               perks=['Dîner compris', 'Table réservée'])])]),
]

# Made-up names, engraved on the crown
PARTNERS = {
    'Portes ouvertes': ['Café des Palmiers'],
    'Soirée en bord de mer': ['Radio Lagune', 'Banque Horizon', 'Hôtel Palmier'],
    'Concert au bord du lac': ['Radio Lagune', 'Studio Kéwé'],
    'Festival des saveurs': ['Radio Lagune', 'Banque Horizon', 'Hôtel Palmier', 'Studio Kéwé', 'Transports Mono', 'Eau des Plateaux'],
}


class Command(BaseCommand):
    help = "Crée dix événements publics fictifs, avec leur affiche (idempotent, hors production)."

    def handle(self, *args, **options):
        refuser_en_production()
        service, created = event_service(), 0
        now = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
        for title, description, colours, moments in EVENTS:
            if EventModel.objects.filter(title=title, created_by_id=None).exists():
                continue
            found = []
            for name, days, hour, length, place, categories in moments:
                start = now + timedelta(hours=6) if hour is None else (now + timedelta(days=days)).replace(hour=hour)
                found.append(Moment(name, start, start + timedelta(hours=length), place, 400, 20, categories=categories))
            event = service.create({'kind': PUBLIC, 'title': title, 'description': description, 'moments': found}, None)
            service.set_poster(event.id, draw_poster(title, found[0].place, colours))
            service.set_partners(event.id, PARTNERS.get(title, []))
            service.publish(event.id)
            created += 1
        self.stdout.write(self.style.SUCCESS(f"{created} événement(s) fictif(s) créé(s)."))
